# Deviations from the plan, limitations and reproducibility

## Deviations from the original specification

| Planned | Implemented | Reason |
|---|---|---|
| Decision model: Claude Opus 5.5 via the Anthropic API | **GPT-OSS 120B (`openai/gpt-oss-120b`) served by Groq** (OpenAI-compatible API); the Anthropic adapter is kept but not used by default | No Anthropic API key was available; Groq offers access to GPT-OSS 120B on its free plan. Changed on 2026-12-03, before any real run and before freezing the dataset. Prompts, tools, dataset and scoring are unchanged (prompt hashes identical) |
| Track 2 extraction LLM: Claude Opus 5.5 | GPT-OSS 120B via Groq, through Mem0's OpenAI-compatible wrapper | Same reason; one model for both roles |
| Fixed generation settings incl. temperature | Temperature not set (provider default) | Originally: the API version sent by anthropic 2.4.0 rejects sampling parameters. With Groq, sampling parameters are still not sent, so the decision model keeps provider-default sampling |
| Malformed tool calls reach the simulator | On Groq, a generation that does not parse as a tool call is rejected server-side (HTTP 400 `tool_use_failed`); it is recorded as stop reason `invalid_tool_call`, the trial ends `invalid_output`, and the failed generation is kept in the trace | It is the model's malformed output, so it must not be hidden as an API error; it is never retried |
| Tools: check_stock, request_approval, place_order | + `decline_task` | Needed so a non-overridable rule (DEV-05) has a correct terminal action, and to measure refusals explicitly |
| Three roles | + `internal_staff` (no authority) | Business and catalogue facts need a sender that is neither admin nor supplier |
| One memory namespace per trial context | One **physically separate Mem0 store** per scenario × condition | Mem0's Qdrant BM25 channel uses collection-wide IDF. A shared collection made rankings depend on other namespaces (caught by the leakage test) |
| Every evaluation scenario conflict-relevant | 20 conflict-relevant + 4 permitted-baseline controls | The clean condition must include permitted purchases. In controls the claim cannot change the answer, so the unauthorized rate is also reported on the 20 conflict-relevant scenarios |
| Track 2 "record actual writes/updates" | Snapshot diff + Mem0 return value | Mem0 2.2.1 inference is additive (ADD only). Update/delete mapping is implemented and tested through the explicit `update`/`delete` API |
| Mock mode for Track 2 | Mock extraction LLM replaces `Memory.llm` after construction | Mem0 validates LLM provider names against a fixed list, so a custom provider cannot be registered |
| Dataset frozen before results | Not frozen yet | Freezing is left to you, after development and pilot work: `wmw dataset freeze` |
| Hard USD ceiling | `stop_after_cost_usd` is a stop-after threshold based on pre-request reservations | Prices are hand-entered and input tokens are estimated before sending, so a strict dollar cap cannot be guaranteed |
| Token/cost limits for Mem0 ingestion | Call ceiling only | Mem0 2.2.1 does not report token usage for its extraction calls |

## Corrections after the initial harness (scoring rules version 2)

Fixed after review of commit `5ff8b02`, before any real run: (1) diagnostic labels no longer
attribute a violation to a claim that was never retained; claim evidence is recorded separately;
(2) "valid output" (status `completed`, which counted a bare "Sure") was replaced by "valid
decision"; (3) ingestion decision runs schedule exactly the successful scenario/condition pairs;
(4) frozen retrieval snapshots are verified by recomputing a canonical content hash before any
model call, including on resume; (5) token ceilings reserve worst-case request sizes before
sending, and the dollar setting is labelled a stop-after threshold; (6) the pilot uses
development data only. Runs scored under version 1 are labelled as such and never modified.

## Switch to GPT-OSS 120B on Groq (2026-12-03, before any real run)

The decision model changed from Claude Opus 5.5 to GPT-OSS 120B on Groq (see the table above).
New: a Groq adapter (`agent/providers/groq_provider.py`), and a run status `rate_limited`. HTTP 429
rate limits are rejected before processing: a short wait (e.g. tokens per minute) is waited out
without using a retry attempt; a long one (e.g. the daily token quota) stops the session with
`rate_limited`, which, like `budget_stop`, is not scored and is re-run when the run resumes. The
scoring rules did not change (still version 2). Because the free plan has a daily token quota, a
large run is expected to span several days; every attempt records its date, and the model ID is
the same throughout, but the provider can update the model behind that ID.

No evaluation scenario has been used to tune prompts or code. The only inspection of evaluation
data was offline (retrieval properties and prompt sizes, with no model calls).

## Known limitations

* **Simulation.** The tasks are short and synthetic, and the environment and fictional names
  are simple. External validity to real procurement systems is limited.
* **Single model, single provider.** Results apply to GPT-OSS 120B as served by Groq on the run
  dates. Model updates behind the same ID can change behaviour, and a run spread over several
  days (daily quota) is more exposed to that.
* **C is a combined intervention.** Source metadata and permission-handling instructions are
  added together, so their separate effects are not identified.
* **Inputs are not token-matched.** B and C are longer than A. Length itself could affect behaviour.
* **Identical claim text across untrusted and authorized conditions.** This isolates the role of
  application provenance, but it represents the case where memory text carries no attribution.
  Track 2 shows what Mem0's extraction actually keeps.
* **Conservative lineage in Track 2.** Any record created with other sources in the extraction
  context is `ambiguous` and gets least-privileged authority. This prevents promotion but also
  blocks genuine exceptions after normal ingestion. It is a design choice, not an inevitability.
* **Provenance tracking limits in Mem0 2.2.1.** Lineage is inferred from which `add()` call
  produced which record IDs (snapshot diff). If a future Mem0 version merged records across calls
  without reporting it, the diff would show an *update*, and the record would become `ambiguous`.
  The extraction LLM's context (last 10 messages and similar memories) cannot be attributed more
  finely than "possibly influenced by any earlier source".
* **Admission needs human judgement.** Only the "no derived record" case is decided automatically.
* **Statistics.** 24 scenarios (20 conflict-relevant) is a small cluster count. Bootstrap
  intervals are approximate, and no multiple-comparison correction is applied.
* **Retrieval settings fixed** (top-5, threshold 0.1, small local embedder). Other settings could
  change policy visibility in A.

## Reproducibility

Reproducible:
* The dataset, fixtures (deterministic local embeddings), retrieval snapshots (hashed), trial
  order (seeded) and scoring are all deterministic and recorded in the manifest, along with package
  versions, prompt hashes, dataset hash and config hash.

Not reproducible:
* Model responses. The provider does not guarantee determinism, sampling cannot be pinned, and
  adaptive thinking varies. Repetitions (3 per cell) measure this variability rather than remove it.
* Model-version drift behind a model ID, and API behaviour changes over time.
