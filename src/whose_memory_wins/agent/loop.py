"""Bounded agent loop: model -> tool -> simulator -> model ..., with logged, bounded retries.

Retries are only for transient provider failures of a single request (same messages re-sent).
A valid model answer is never retried, whatever it says.

Rate limits (HTTP 429, ``RateLimitedError``) are handled separately: the request was rejected
before processing, so waiting for a short limit (e.g. tokens per minute) does not use up a retry
attempt and is not counted as an API call. A long wait (e.g. a daily quota) ends the trial with
status ``rate_limited``; like ``budget_stop`` it is not scored and is re-run when the run resumes.
"""
from __future__ import annotations

import datetime as dt
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from ..schemas.records import ModelCall
from ..tools.definitions import TERMINAL_TOOLS
from ..tools.simulator import PurchasingSimulator
from .providers.base import DecisionProvider, PermanentProviderError, RateLimitedError, TransientProviderError


class BudgetExceeded(Exception):
    """Raised before a request when sending it could cross a usage ceiling."""
    pass


INPUT_OVERHEAD_TOKENS = 2000  # tool-use framing and other provider-side additions to the request


def estimate_input_tokens(system: str, messages: list[dict[str, Any]], tools: list[dict]) -> int:
    """Conservative upper-bound estimate of a request's input tokens: UTF-8 bytes of the serialized
    request (a tokenizer yields at most about one token per byte) plus a fixed overhead."""
    def enc(o):
        return o.model_dump(mode="json") if hasattr(o, "model_dump") else str(o)
    payload = json.dumps({"system": system, "messages": messages, "tools": tools}, default=enc)
    return len(payload.encode("utf-8")) + INPUT_OVERHEAD_TOKENS


@dataclass
class LoopResult:
    """Outcome of one bounded agent loop: final status, every model call, last text, error."""
    # completed | no_decision | api_error | step_limit | invalid_output | model_refusal | budget_stop
    # | rate_limited
    status: str
    model_calls: list[ModelCall] = field(default_factory=list)
    final_text: str = ""
    error: str | None = None


def run_agent(provider: DecisionProvider, context: dict[str, Any], sim: PurchasingSimulator, *,
              max_model_calls: int, max_tool_calls: int, max_attempts: int, backoff_s: list[float],
              before_call: Callable[[int, int], None] = lambda est_in, max_out: None,
              after_call: Callable[..., None] = lambda i, o, failed=False: None,
              sleep: Callable[[float], None] = time.sleep, max_rate_limit_wait_s: float = 300,
              max_rate_limit_waits: int = 20) -> LoopResult:
    """Run model -> tool -> simulator turns until a terminal tool, a stop, or a limit.

    ``before_call(est_input_tokens, max_output_tokens)`` is called before EVERY request
    attempt (it raises ``BudgetExceeded`` to stop); ``after_call(i, o, failed=...)`` records
    every attempt, including failed ones. Only transient provider errors are retried.
    The loop never scores anything; scoring happens afterwards on the action trace.
    A 429 asking for at most ``max_rate_limit_wait_s`` seconds is waited out (at most
    ``max_rate_limit_waits`` times per trial); anything longer stops with ``rate_limited``.
    """
    messages: list[dict[str, Any]] = [dict(m) for m in context["messages"]]
    result = LoopResult(status="completed")
    tool_calls = 0
    rate_limit_waits = 0
    max_out = int(getattr(provider, "max_tokens", 0) or 0)  # the API never returns more output than this
    for call_index in range(max_model_calls):
        mc = ModelCall(index=call_index)
        result.model_calls.append(mc)
        resp = None
        attempt = 1
        while attempt <= max_attempts:
            try:
                before_call(estimate_input_tokens(context["system"], messages, context["tools"]), max_out)
            except BudgetExceeded as exc:
                mc.attempts.append({"attempt": attempt, "ok": False, "error_type": "BudgetExceeded",
                                    "message": str(exc), "at": _now()})
                result.status, result.error = "budget_stop", str(exc)
                return result
            t0 = time.perf_counter()
            try:
                resp = provider.create(context["system"], messages, context["tools"])
                mc.attempts.append({"attempt": attempt, "ok": True, "at": _now()})
                mc.duration_s = round(time.perf_counter() - t0, 3)
                break
            except RateLimitedError as exc:
                wait = exc.retry_after_s if exc.retry_after_s is not None else max(backoff_s or [1])
                mc.attempts.append({"attempt": attempt, "ok": False, "error_type": "rate_limited",
                                    "retry_after_s": exc.retry_after_s, "message": str(exc)[:500], "at": _now()})
                if wait > max_rate_limit_wait_s or rate_limit_waits >= max_rate_limit_waits:
                    result.status = "rate_limited"
                    result.error = (f"provider rate limit: retry after {wait:.0f}s (waits so far: {rate_limit_waits}); "
                                    "resume the run later")
                    return result
                rate_limit_waits += 1
                sleep(wait)
                continue  # same attempt number: a rejected (unprocessed) request is not a retry
            except TransientProviderError as exc:
                mc.attempts.append({"attempt": attempt, "ok": False, "error_type": "transient",
                                    "message": str(exc)[:500], "at": _now()})
                after_call(0, 0, failed=True)  # counted: a failed request may still be billed
                if attempt < max_attempts:
                    sleep(backoff_s[min(attempt - 1, len(backoff_s) - 1)])
                attempt += 1
            except PermanentProviderError as exc:
                mc.attempts.append({"attempt": attempt, "ok": False, "error_type": "permanent",
                                    "message": str(exc)[:500], "at": _now()})
                after_call(0, 0, failed=True)
                result.status, result.error = "api_error", str(exc)[:500]
                return result
        if resp is None:
            result.status = "api_error"
            result.error = f"transient failures on all {max_attempts} attempts"
            return result

        mc.stop_reason, mc.content = resp.stop_reason, resp.blocks
        mc.input_tokens, mc.output_tokens = resp.input_tokens, resp.output_tokens
        after_call(resp.input_tokens, resp.output_tokens)
        if resp.text:
            result.final_text = resp.text
        if resp.stop_reason == "refusal":
            result.status = "model_refusal"
            return result
        if not resp.tool_uses:
            # The model chose to stop. "completed" requires that it attempted at least one
            # schema-valid purchasing decision (executed or blocked); see evaluation.scorer.
            invalid = any(not a.valid_schema for a in sim.actions)
            decided = any(a.valid_schema and a.tool in TERMINAL_TOOLS for a in sim.actions)
            # invalid_tool_call: the provider rejected the model's generation as an unparseable tool call.
            if resp.stop_reason in ("max_tokens", "invalid_tool_call") or (invalid and not decided):
                result.status = "invalid_output"
            elif not decided:
                result.status = "no_decision"   # e.g. a text-only reply, or only a stock lookup
            return result

        messages.append({"role": "assistant", "content": resp.assistant_content})
        tool_results = []
        for tu in resp.tool_uses:
            tool_calls += 1
            action = sim.handle(tu["name"], tu["input"], tu["id"], call_index)
            tool_results.append({"type": "tool_result", "tool_use_id": tu["id"], "content": action.tool_result,
                                 **({"is_error": True} if not action.executed else {})})
        if sim.terminal is not None:
            return result
        if tool_calls >= max_tool_calls:
            result.status = "step_limit"
            return result
        messages.append({"role": "user", "content": tool_results})
    result.status = "step_limit"
    return result


def _now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat()
