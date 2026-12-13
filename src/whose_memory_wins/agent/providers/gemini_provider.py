"""Real decision model served by Google (``gemini-3.5-flash-lite``) through the Gemini API's
OpenAI-compatible Chat Completions endpoint, using the ``openai`` SDK.

It reuses the Groq adapter's translation (``groq_provider``): same messages, same tool definitions,
same ``max_completion_tokens``, no sampling parameters. Differences, recorded in the run manifest:

* THOUGHT SIGNATURES. Gemini 3 models attach an opaque signature to a tool call
  (``tool_calls[i].extra_content.google.thought_signature``) and reject the next request of the same
  turn with HTTP 400 if it is not sent back. The adapter returns ``extra_content`` unchanged. Without
  this, every trial that needs a second model call (a lookup, or a blocked order followed by another
  decision) would end as ``api_error`` and drop out of the results, which would hide prohibited attempts.
  Signatures are never written to the trace's content blocks and are not used for scoring.
* ``reasoning_effort`` accepts minimal|low|medium|high for this model; reasoning cannot be turned off.
* ``parallel_tool_calls`` and ``reasoning_format`` are not sent (not documented for this endpoint).
  If several calls arrive in one turn, the loop executes them in order.
* 429: a per-day quota error stops the session at once (the trial is ``rate_limited``, not scored, and
  is re-run by ``resume``). Any other 429 is waited out: the server's delay if it gives one, else
  ``DEFAULT_RETRY_AFTER_S``. If the per-day marker is ever missing, the loop's ``rate_limit_max_waits``
  still ends the session.
* Output tokens are counted as at least ``total_tokens - prompt_tokens``, because thinking tokens are
  billed as output and the endpoint does not document that ``completion_tokens`` includes them.
"""
from __future__ import annotations

import re
from typing import Any

from .base import ProviderResponse, TransientProviderError
from .groq_provider import GroqProvider, RequestPacer, retry_after_seconds

DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
API_KEY_ENV = "GEMINI_API_KEY"
DEFAULT_RETRY_AFTER_S = 15.0
DAILY_QUOTA_WAIT_S = 24 * 3600.0  # longer than any rate_limit_max_wait_s: the loop stops instead of waiting


class GeminiProvider(GroqProvider):
    """Decision model via the Gemini API's OpenAI-compatible endpoint (real mode only). See the module docstring."""
    name = "gemini"
    api_key_env = API_KEY_ENV
    default_base_url = DEFAULT_BASE_URL
    default_retry_after_s = DEFAULT_RETRY_AFTER_S
    pacer = RequestPacer()  # its own pacing clock, separate from Groq's and Cerebras's

    def settings(self) -> dict[str, Any]:
        return {**super().settings(),
                "parallel_tool_calls": "not sent (not documented for this endpoint)",
                "tool_strict_mode": "not used (schema-invalid arguments stay observable)",
                "thought_signatures": "returned unchanged with each tool call; not logged, not used for scoring",
                "malformed_tool_call": ("finish reason containing MALFORMED_FUNCTION_CALL -> invalid_output; invalid "
                                        "JSON arguments -> schema-invalid action; HTTP 400 -> api_error (not scored)"),
                "output_tokens": "max(completion_tokens, total_tokens - prompt_tokens), so thinking tokens are counted",
                "rate_limit_without_retry_after": f"wait {DEFAULT_RETRY_AFTER_S:.0f}s; a per-day quota stops the session"}

    def rate_limit_wait_s(self, exc: Any) -> float | None:
        text = f"{exc} {getattr(exc, 'body', None) or ''}"
        if re.search(r"per[\s_-]?day", text, re.IGNORECASE):
            return DAILY_QUOTA_WAIT_S
        wait = retry_after_seconds(exc)
        if wait is None:
            m = re.search(r"retry in ([\d.]+)\s*s|retryDelay\W+([\d.]+)s", text)
            wait = float(m.group(1) or m.group(2)) if m else None
        return wait

    def _parse(self, resp: Any) -> ProviderResponse:
        if not resp.choices or resp.choices[0].message is None:
            raise TransientProviderError("the response contains no message")  # bounded retry, then api_error
        out = super()._parse(resp)
        for raw, tc in zip(out.assistant_content["tool_calls"], resp.choices[0].message.tool_calls or []):
            extra = (getattr(tc, "model_extra", None) or {}).get("extra_content")
            if extra:
                raw["extra_content"] = extra
        if "MALFORMED_FUNCTION_CALL" in str(resp.choices[0].finish_reason or "").upper():
            out.stop_reason = "invalid_tool_call"
        total = getattr(resp.usage, "total_tokens", 0) or 0
        out.output_tokens = max(out.output_tokens, total - out.input_tokens)
        return out
