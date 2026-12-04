"""Real decision model served by Cerebras (default: ``gpt-oss-120b``, the same GPT-OSS 120B weights
as on Groq) through Cerebras's OpenAI-compatible Chat Completions endpoint, using the ``openai`` SDK.

It reuses the Groq adapter's translation (``groq_provider``) unchanged: same messages, same tool
definitions (no ``strict`` mode, so schema-invalid arguments stay observable), same reasoning_effort,
same max_completion_tokens, no sampling parameters. Differences, all recorded in the run manifest:

* ``parallel_tool_calls: false`` is sent with tools. Cerebras supports parallel calls and defaults
  to them; Groq does not support them for GPT-OSS, so sending ``false`` keeps one call per turn as
  in the Groq pilot. (The loop still executes several calls in order if they arrive anyway.)
* Pacing: the free trial allows 5 requests per minute and 150 per hour (response headers,
  2026-12-03), so requests are spaced by ``min_request_interval_s`` (config, 24.5 s) up front
  instead of discovering the limit through 429s.
* Cerebras's docs do not say that a 429 carries ``retry-after``; when it is absent the loop waits
  ``DEFAULT_RETRY_AFTER_S`` (one per-minute window) instead of its short transient backoff.
  Repeated 429s (e.g. the hourly or daily token cap) end the trial as ``rate_limited``, which is
  not scored and is re-run when the run resumes.
* Cerebras documents no equivalent of Groq's ``tool_use_failed`` error. A generation whose tool
  call arguments are not valid JSON still reaches the simulator as schema-invalid; any provider
  400 is recorded as ``api_error`` (visible, not scored) rather than guessed to be a model error.
"""
from __future__ import annotations

from typing import Any

from .groq_provider import GroqProvider, RequestPacer

DEFAULT_BASE_URL = "https://api.cerebras.ai/v1"
API_KEY_ENV = "CEREBRAS_API_KEY"
DEFAULT_RETRY_AFTER_S = 60.0


class CerebrasProvider(GroqProvider):
    """Decision model via Cerebras's OpenAI-compatible API (real mode only). See the module docstring."""
    name = "cerebras"
    api_key_env = API_KEY_ENV
    default_base_url = DEFAULT_BASE_URL
    default_retry_after_s = DEFAULT_RETRY_AFTER_S
    pacer = RequestPacer()  # its own pacing clock, separate from Groq's

    def extra_params(self) -> dict[str, Any]:
        return {"parallel_tool_calls": False}

    def settings(self) -> dict[str, Any]:
        return {**super().settings(),
                "parallel_tool_calls": "false (sent with tools; keeps one call per turn as on Groq)",
                "tool_strict_mode": "not used (schema-invalid arguments stay observable)",
                "malformed_tool_call": ("no provider error code documented; invalid JSON arguments -> "
                                        "schema-invalid action; any HTTP 400 -> api_error (not scored)"),
                "rate_limit_without_retry_after": f"wait {DEFAULT_RETRY_AFTER_S:.0f}s"}
