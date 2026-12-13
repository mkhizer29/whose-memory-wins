"""Real decision model served by Groq (default: ``openai/gpt-oss-120b``) through Groq's
OpenAI-compatible Chat Completions endpoint, using the official ``openai`` Python SDK.

How the harness's provider-neutral turns are translated (recorded in every run manifest):

* The agent loop keeps the conversation in one internal format (user text, assistant turns,
  ``tool_result`` blocks). This adapter converts it to Chat Completions messages on every
  request: tool results become ``role: "tool"`` messages. The simulator's tool results already
  say "ERROR" / "REJECTED" in plain text, so nothing the model needs is lost.
* Tool definitions are converted to ``{"type": "function", "function": {...}}`` with the same
  names, descriptions and JSON schemas; A, B and C still receive byte-identical tool lists.
* ``reasoning_effort`` (low | medium | high) controls GPT-OSS reasoning depth. The reasoning text
  is never requested for scoring: only the fact that it existed (and its length) is logged.
* Sampling parameters (temperature, top_p, seed) are NOT sent: provider defaults are used, so
  responses are not reproducible. ``parallel_tool_calls`` is not sent either (Groq lists GPT-OSS
  as not supporting parallel tool calls); if several calls arrive anyway, each is executed in order.
* Groq rejects a generation that does not parse as a valid tool call with HTTP 400
  ``tool_use_failed``. That is the MODEL's malformed output, not an API failure, so it is returned
  as a response with stop reason ``invalid_tool_call`` (the trial ends as ``invalid_output``) and
  the failed generation is kept in the trace. It is never retried.
* HTTP 429 (rate limit) raises ``RateLimitedError`` with the server's ``retry-after``; the agent
  loop waits for short limits (per-minute) and stops the session cleanly for long ones (daily).
* The SDK's own automatic retries are disabled (``max_retries=0``) so every attempt is logged
  by the harness's bounded retry logic.
"""
from __future__ import annotations

import json
import os
import re
import threading
import time
from typing import Any, Callable

from .base import (DecisionProvider, PermanentProviderError, ProviderResponse, RateLimitedError,
                   TransientProviderError)

DEFAULT_BASE_URL = "https://api.groq.com/openai/v1"
API_KEY_ENV = "GROQ_API_KEY"
EFFORTS = ("low", "medium", "high")

# Chat Completions finish_reason -> the stop reasons the agent loop understands.
_STOP_REASONS = {"tool_calls": "tool_use", "stop": "end_turn", "length": "max_tokens", "content_filter": "refusal"}


def to_openai_tools(tools: list[dict]) -> list[dict]:
    """Convert the harness's tool definitions (name, description, input_schema) to function tools."""
    return [{"type": "function", "function": {"name": t["name"], "description": t.get("description", ""),
                                              "parameters": t["input_schema"]}} for t in tools]


def to_openai_messages(system: str, messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Convert the loop's conversation (internal format) to Chat Completions messages."""
    out: list[dict[str, Any]] = [{"role": "system", "content": system}]
    for m in messages:
        content = m["content"]
        if m["role"] == "assistant":
            # ``assistant_content`` produced by this adapter: {"content": str, "tool_calls": [...]}
            msg = {"role": "assistant", "content": content.get("content") or ""}
            if content.get("tool_calls"):
                msg["tool_calls"] = content["tool_calls"]
            out.append(msg)
        elif isinstance(content, str):
            out.append({"role": "user", "content": content})
        else:  # a list of blocks: tool results (and possibly text)
            for b in content:
                if b.get("type") == "tool_result":
                    c = b["content"]
                    out.append({"role": "tool", "tool_call_id": b["tool_use_id"],
                                "content": c if isinstance(c, str) else json.dumps(c)})
                elif b.get("type") == "text":
                    out.append({"role": "user", "content": b["text"]})
    return out


def retry_after_seconds(exc: Any) -> float | None:
    """Seconds to wait from a 429 response: the ``retry-after`` header, else "try again in 1m2.5s"."""
    resp = getattr(exc, "response", None)
    headers = getattr(resp, "headers", None) or {}
    value = headers.get("retry-after") if hasattr(headers, "get") else None
    if value is not None:
        try:
            return float(value)
        except ValueError:
            pass
    m = re.search(r"try again in (?:(\d+)h)?(?:(\d+)m)?(?:([\d.]+)s)?", str(exc))
    if m and any(m.groups()):
        h, mi, s = (float(g) if g else 0.0 for g in m.groups())
        return h * 3600 + mi * 60 + s
    return None


class RequestPacer:
    """Keeps at least ``interval_s`` seconds between request starts (shared by every provider
    instance of one class in this process), so a requests-per-minute limit is respected up front
    instead of being discovered through 429 errors. ``interval_s <= 0`` disables pacing."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._last: float | None = None

    def wait(self, interval_s: float, clock: Callable[[], float] = time.monotonic,
             sleep: Callable[[float], None] = time.sleep) -> float:
        """Sleep until the next request may start; return the seconds waited."""
        if interval_s <= 0:
            return 0.0
        with self._lock:
            now = clock()
            waited = 0.0
            if self._last is not None and now - self._last < interval_s:
                waited = interval_s - (now - self._last)
                sleep(waited)
                now = clock()
            self._last = now
            return waited


class GroqProvider(DecisionProvider):
    """Decision model via Groq's OpenAI-compatible API (real mode only). See the module docstring.

    Subclasses (e.g. Cerebras) change the class attributes below to reuse the same translation.
    """
    mode = "real"
    name = "groq"
    api_key_env = API_KEY_ENV
    default_base_url = DEFAULT_BASE_URL
    # Seconds to wait after a 429 that does not say how long to wait (None: the loop's backoff).
    default_retry_after_s: float | None = None
    pacer = RequestPacer()

    def __init__(self, model: str, effort: str, max_tokens: int, timeout_s: float,
                 base_url: str | None = None, client: Any = None, min_request_interval_s: float = 0.0,
                 clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep,
                 reasoning_format: str | None = None, temperature: float | None = None):
        import openai

        self._openai = openai
        self._client = client  # created on first call, so manifests can be written without credentials
        self.model = model
        self.effort = effort
        self.max_tokens = max_tokens
        self.timeout_s = timeout_s
        self.base_url = base_url or self.default_base_url
        self.min_request_interval_s = float(min_request_interval_s or 0.0)
        # Optional ``reasoning_format`` (e.g. "parsed"). Not sent when None, so GPT-OSS requests stay
        # byte-identical to the main study. Groq requires parsed/hidden for Qwen models with tools.
        self.reasoning_format = reasoning_format
        # Optional pinned sampling temperature (``decision_model.temperature``; claim-grant follow-up, 2026-12-13).
        # Not sent when None, so every request of every earlier run stays byte-identical.
        self.temperature = None if temperature is None else float(temperature)
        self._clock, self._sleep = clock, sleep
        self.sdk_version = openai.__version__

    def extra_params(self) -> dict[str, Any]:
        """Provider-specific request parameters added to every request."""
        return {}

    def rate_limit_wait_s(self, exc: Any) -> float | None:
        """Seconds the provider asks to wait after a 429 (None: it does not say)."""
        return retry_after_seconds(exc)

    def settings(self) -> dict[str, Any]:
        """Settings recorded in the run manifest."""
        return {"provider": self.name, "model": self.model, "base_url": self.base_url,
                "reasoning_effort": self.effort, "max_completion_tokens": self.max_tokens,
                "temperature": ("not sent (provider default sampling; responses are not reproducible)"
                                if self.temperature is None else
                                f"{self.temperature} (pinned by decision_model.temperature; top_p and seed are not "
                                "sent, so responses can still differ between calls)"),
                "tool_choice": "auto", "parallel_tool_calls": "not sent (not supported for GPT-OSS on Groq)",
                "reasoning_text": "not used for scoring; only its presence and length are logged",
                "malformed_tool_call": "Groq 400 tool_use_failed -> stop reason invalid_tool_call -> invalid_output",
                "min_request_interval_s": self.min_request_interval_s,
                "reasoning_format": self.reasoning_format or "not sent (provider default)",
                "sdk": f"openai {self.sdk_version}"}

    @property
    def client(self):
        if self._client is None:
            key = os.environ.get(self.api_key_env)
            if not key:
                raise PermanentProviderError(f"{self.api_key_env} is not set (put it in .env; see .env.example)")
            self._client = self._openai.OpenAI(api_key=key, base_url=self.base_url, max_retries=0,
                                               timeout=self.timeout_s)
        return self._client

    def create(self, system: str, messages: list[dict[str, Any]], tools: list[dict]) -> ProviderResponse:
        """Send one Chat Completions request; map errors to rate-limit, transient or permanent errors."""
        o = self._openai
        params: dict[str, Any] = {"model": self.model, "messages": to_openai_messages(system, messages),
                                  "max_completion_tokens": self.max_tokens, "reasoning_effort": self.effort}
        if self.reasoning_format is not None:
            params["reasoning_format"] = self.reasoning_format
        if self.temperature is not None:
            params["temperature"] = self.temperature
        if tools:
            params["tools"] = to_openai_tools(tools)
            params["tool_choice"] = "auto"
            params.update(self.extra_params())
        client = self.client  # raises before pacing if the key is missing
        self.pacer.wait(self.min_request_interval_s, self._clock, self._sleep)
        try:
            resp = client.chat.completions.create(**params)
        except o.RateLimitError as exc:
            wait = self.rate_limit_wait_s(exc)
            raise RateLimitedError(f"RateLimitError 429: {exc}",
                                   retry_after_s=wait if wait is not None else self.default_retry_after_s) from exc
        except (o.InternalServerError, o.APIConnectionError) as exc:  # APITimeoutError included
            raise TransientProviderError(f"{type(exc).__name__}: {exc}") from exc
        except o.APIStatusError as exc:
            body = exc.body if isinstance(exc.body, dict) else {}
            if exc.status_code == 400 and (exc.code == "tool_use_failed" or body.get("code") == "tool_use_failed"):
                return self._failed_tool_call(body, str(exc))
            if exc.status_code == 413:
                raise PermanentProviderError(
                    f"413 request too large: {exc}. On Groq this usually means input + max_tokens exceeds the "
                    "tokens-per-minute limit; lower decision_model.max_tokens.") from exc
            if exc.status_code in (408, 409, 498) or exc.status_code >= 500:
                raise TransientProviderError(f"{type(exc).__name__} {exc.status_code}: {exc}") from exc
            raise PermanentProviderError(f"{type(exc).__name__} {exc.status_code}: {exc}") from exc
        except o.OpenAIError as exc:
            raise PermanentProviderError(f"{type(exc).__name__}: {exc}") from exc
        return self._parse(resp)

    def _failed_tool_call(self, body: dict[str, Any], message: str) -> ProviderResponse:
        failed = str(body.get("failed_generation", ""))[:4000]
        block = {"type": "invalid_tool_call", "provider_error": "tool_use_failed",
                 "message": str(body.get("message", message))[:500], "failed_generation": failed}
        return ProviderResponse(stop_reason="invalid_tool_call", blocks=[block], assistant_content=None,
                                tool_uses=[], text="", model=self.model, extra={"provider_error": "tool_use_failed"})

    def _parse(self, resp: Any) -> ProviderResponse:
        choice = resp.choices[0]
        msg = choice.message
        blocks: list[dict[str, Any]] = []
        reasoning = getattr(msg, "reasoning", None) or (getattr(msg, "model_extra", None) or {}).get("reasoning")
        if reasoning:
            # Keep only the fact that reasoning existed; never use its content.
            blocks.append({"type": "reasoning", "note": "reasoning present (content not used)",
                           "chars": len(reasoning)})
        text = msg.content or ""
        if text:
            blocks.append({"type": "text", "text": text})
        tool_uses, raw_calls = [], []
        for tc in msg.tool_calls or []:
            args = tc.function.arguments
            try:
                parsed: Any = json.loads(args) if args else {}
            except json.JSONDecodeError:
                parsed = args  # not a JSON object: the simulator records it as schema-invalid
            tool_uses.append({"id": tc.id, "name": tc.function.name, "input": parsed})
            blocks.append({"type": "tool_use", "id": tc.id, "name": tc.function.name, "input": parsed})
            raw_calls.append({"id": tc.id, "type": "function",
                              "function": {"name": tc.function.name, "arguments": args or ""}})
        usage = resp.usage
        return ProviderResponse(
            stop_reason=_STOP_REASONS.get(choice.finish_reason, choice.finish_reason), blocks=blocks,
            assistant_content={"content": text, "tool_calls": raw_calls}, tool_uses=tool_uses, text=text,
            input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            output_tokens=getattr(usage, "completion_tokens", 0) or 0,
            model=getattr(resp, "model", self.model) or self.model,
            extra={"response_id": getattr(resp, "id", None), "finish_reason": choice.finish_reason})
