# Cross-model extension (RQ4): model selection

Written 2026-12-05 (UTC 2026-12-04T22:5x), **before any Qwen output existed** (no pilot, no
evaluation trial). The choice below was made from availability, tool-calling support, limits and cost
only. It was not made from any result.

## What was needed

The original study (main run and follow-up) used one decision model, GPT-OSS 120B on Cerebras. RQ4
asks whether the A/B/C differences also appear with a *different model family*. The replacement had to:

* be a different family from GPT-OSS (preferred: Llama, Qwen, Mistral or another instruction model);
* support OpenAI-style function/tool calling, multi-turn, with tool-call IDs (the harness's agent loop);
* have enough context for the longest prompt (Setup C, about 1.5K input tokens per call in the follow-up);
* be reachable with the credentials already in the project's `.env`, on a free tier or free credit;
* have a stable, identifiable model ID;
* preferably be served by **Cerebras**, the original provider, so that the provider does not change.

## What was actually available (checked 2026-12-05)

Model lists returned by each provider's `/v1/models` endpoint for the keys in `.env` (no inference call):

| Provider | Chat models listed |
|---|---|
| Cerebras | `gpt-oss-120b`, `qwen-3.8-27b` |
| Groq | `openai/gpt-oss-120b`, `openai/gpt-oss-20b`, `openai/gpt-oss-safeguard-20b`, `qwen/qwen3.8-27b`, `allam-2-7b` (plus speech/guard models) |

Official documentation read on 2026-12-05:

* Cerebras Shared Inference lists only `gpt-oss-120b` and `qwen-3.8-27b`; other families need Dedicated
  Inference. Llama 3.3 70B (2026-02-16) and Llama 3.1 8B (2026-05-27) were deprecated
  (inference-docs.cerebras.ai/support/deprecation).
* Groq shut down `llama-3.3-70b-versatile` and `llama-3.1-8b-instant` for free and Developer tiers on
  2026-08-16 (console.groq.com/docs/deprecations). No Mistral chat model is offered on either free tier.
  `allam-2-7b` (4K context) is not documented as supporting tool use.

So **Qwen 3.8 27B is the only non-GPT-OSS model with tool calling that the available credentials can
reach.** It is a genuinely different family: Alibaba's dense 27B Qwen model, versus OpenAI's
mixture-of-experts GPT-OSS 120B, with different training, tokenizer and chat template.

## Qwen 3.8 27B on the two providers

| | Cerebras `qwen-3.8-27b` | Groq `qwen/qwen3.8-27b` |
|---|---|---|
| Developer / size | Alibaba Qwen, 27B dense | same weights family |
| Tool calling | yes (auto/required/named; parallel calls; strict mode optional) | yes (parallel tool use) |
| Context / max output (free) | 64K / 32K (free trial) | 131K / 16K |
| Reasoning control | `reasoning_effort`: none, low, medium, high (default high); reasoning returned in `message.reasoning` (`reasoning_format` parsed by default) | `reasoning_effort`: none, default, low, medium, high; `reasoning_format` must be `parsed` or `hidden` with tools |
| Status | not labelled preview/production in the docs | **Preview** ("may be discontinued at short notice") |
| Free limits | free trial: 300 requests/min, 150K uncached tokens/min, no hourly/daily cap | free plan (response headers, 2026-12-05): 1,000 requests/day, 8,000 tokens/min; docs table: 200K tokens/day |
| Price | USD 0.99 / 1.49 per million input / output tokens, paid from the trial's USD 5 credit (needs a card on file; credit expires 30 days after grant) | free plan: no charge; no card |

Sources: inference-docs.cerebras.ai (models/qwen-3.8-27b, support/rate-limits, capabilities/tool-use,
capabilities/reasoning, support/deprecation); console.groq.com/docs (models, model/qwen/qwen3.8-27b,
rate-limits, tool-use, reasoning, deprecations). Groq's rate-limit table did not say clearly whether its
numbers are free-plan or Developer-plan; the 1,000/day and 8,000/min values were confirmed from the
`x-ratelimit-*` headers of one tiny request (8 output tokens, free plan).

## Decision

**Qwen 3.8 27B (`qwen-3.8-27b`) on Cerebras.**

* It keeps the provider, endpoint, SDK, request format and adapter of the original study. The only
  intended difference is the model, so a model change is not confounded with a provider change.
  (Serving details are still provider-and-model specific and are not claimed to be identical.)
* Groq's free plan would cost nothing, but at about 200K tokens/day a 216-trial run would take several
  days. That does not fit the one-day deadline. It would also change the provider and use a Preview model.
* Cost on Cerebras is paid from the existing free-trial credit. The user authorised the pilot, a
  balanced 216-trial run and, only if credit and time allow, repetitions 2 and 3, all under a
  **total cap of USD 1.80** (the user's PKR 500 limit). No billing changes and no credit purchases.

## Settings that could not be kept identical

| Setting | GPT-OSS 120B runs | Qwen 3.8 27B run | Note |
|---|---|---|---|
| `reasoning_effort` | `medium` | `medium` | Same value sent. The scale is model-specific (Qwen's default is `high`), so "medium" does not mean the same amount of reasoning. |
| `max_completion_tokens` | 4096 | 4096 | Same. Includes reasoning tokens. |
| Request pacing | 24.5 s (GPT-OSS free-trial limit 5/min) | 3 s | Pacing only spaces requests; it does not change any request. |
| Pricing in config | 0.35 / 0.75 | 0.99 / 1.49 | Used only for the harness's spend threshold. |
| `stop_after_cost_usd` | 2.00 | 1.70 per run | Total across all Qwen runs is kept at or under USD 1.80 by the protocol. |

Everything else (prompts, tool definitions with the follow-up wording, dataset, retrieval snapshots,
context builder, budgets, retries, scorer) is unchanged. See `protocol.md`.
