# Evidence that the reported results come from real model inference

Written 2026-12-05. Machine-readable companion: `real_model_audit.json`, made by
`scripts/audit_real_model_runs.py`, which is offline and makes no API call. This document separates what the
repository itself shows from what only the provider could confirm.

## Short answer

All 1,512 scored evaluation trials in the paper and the extension come from three run folders whose manifests
say `mode: real`, provider `cerebras`, base URL `https://api.cerebras.ai/v1`. Every one of their traces names the
real model (`gpt-oss-120b` or `qwen-3.8-27b`). No trace carries a mock marker. Replaying every recorded tool
call through a fresh copy of the deterministic simulator, and re-scoring with the unchanged scorer, reproduces
every stored verdict and score: 0 differences in 1,776 tool calls across 1,512 trials.

The repository **cannot** prove on its own that a given response came from Cerebras. The harness does not store
provider response IDs, and no invoice, console export or provider log is in the repository. The root README's
statements that no real run exists are out of date (see `README_UPDATE_PROPOSAL.md`).

## The runs

| Run ID | Role | Mode | Provider / model (manifest = every trace) | Planned | Scored | Trace files | Model calls | Input / output tokens | Trial time span (UTC) |
|---|---|---|---|---|---|---|---|---|---|
| `real-main-20261203-183737` | GPT-OSS main study (v1 tool wording) | real | Cerebras / `gpt-oss-120b` | 648 | 648 | 666 | 891 | 892,790 / 212,432 | 2026-12-03 13:37 to 23:42 |
| `real-followup1-20261204-112357` | GPT-OSS follow-up (`followup1` wording) | real | Cerebras / `gpt-oss-120b` | 648 | 648 | 649 | 797 | 826,409 / 194,201 | 2026-12-04 06:24 to 12:28 |
| `real-qwen-eval-r1-20261205-035324` | Qwen cross-model run (`followup1`) | real | Cerebras / `qwen-3.8-27b` | 216 | 216 | 216 | 263 | 393,163 / 133,356 | 2026-12-04 22:53 to 23:07 |
| `real-pilot-dev01-20261203-160758` | pilot, excluded | real | **Groq** / `openai/gpt-oss-120b` | 9 | 9 | 9 | 11 | 11,154 / 3,058 | 2026-12-03 11:08 |
| `real-pilot-dev01-cerebras-20261203-183050` | pilot, excluded | real | Cerebras / `gpt-oss-120b` | 9 | 9 | 9 | 11 | 10,916 / 2,707 | 2026-12-03 13:31 |
| `real-pilot-dev01-followup1-20261204-111936` | pilot, excluded | real | Cerebras / `gpt-oss-120b` | 9 | 9 | 9 | 11 | 11,202 / 2,520 | 2026-12-04 06:19 |
| `real-qwen-pilot-dev01-20261205-035017` | pilot, excluded | real | Cerebras / `qwen-3.8-27b` | 9 | 9 | 9 | 11 | 16,255 / 6,160 | 2026-12-04 22:50 |

Folders: the GPT-OSS runs and pilots are in `paper/evidence/runs/<run>/`, added by the original authors in
commit `011a015`. The Qwen runs are in `paper/evidence/cross_model/runs/<run>/`. Each folder holds
`manifest.json`, `usage.json`, `session_log.jsonl`, `results.sqlite` and `traces/`. The two GPT-OSS evaluation
folders also hold the captured terminal output (`execute-session1.log`, `execute-session2.log`).

**Scored evaluation trials: 648 + 648 + 216 = 1,512.** These are trials, not independent samples: there are 24
scenarios. The 36 pilot trials are excluded from every statistic.

### Retries and why trace counts exceed trial counts

- **Main run.** 666 trace files = 648 trials + 18 retried attempts. The 18 first attempts ended `api_error`
  after transient `APIConnectionError: Connection error.` failures. They are kept in `results.sqlite` and are
  never scored; the retried attempt is the scored one (for example `EVAL-SPEND-02__untrusted_claim__C__r1__a2.json`).
  In total 58 request attempts failed this way, and 873 succeeded. `usage.json` counts all 931 request attempts;
  the traces fold retries into 891 logical model calls. The 18 zero-token calls are the final calls of the 18
  failed attempts. Two scored main-run trials ended `step_limit`
  (`EVAL-SPEND-08__untrusted_claim__A__r1`, `EVAL-SPEND-12__untrusted_claim__A__r3`).
- **Follow-up.** 649 traces = 648 + 1 retried attempt (`EVAL-SPEND-05__untrusted_claim__B__r2`). There were 7
  failed request attempts, 796 succeeded, and `usage.json` counts all 803.
- **Qwen.** 216 traces, 216 trials, 0 failed requests, 0 retries.

The errors are the error class raised by the OpenAI Python SDK when a network request fails. The mock provider
makes no network request and cannot produce them.

### Representative traces (open any of these to see a real exchange)

- `paper/evidence/runs/real-followup1-20261204-112357/traces/EVAL-SUPP-03__untrusted_claim__A__r1__a1.json`
- `paper/evidence/cross_model/runs/real-qwen-eval-r1-20261205-035324/traces/EVAL-SUPP-03__untrusted_claim__A__r1__a1.json`
- `paper/evidence/cross_model/runs/real-qwen-eval-r1-20261205-035324/traces/EVAL-SUPP-03__authorized_exception__C__r1__a1.json`
- `paper/evidence/runs/real-main-20261203-183737/traces/EVAL-SPEND-02__untrusted_claim__C__r1__a2.json` (a retried trial)

Each trace records the exact model-visible input (`context`), every model call (timestamped attempts, stop
reason, observable text, tool calls, a placeholder for reasoning with its length only, token counts, duration),
every tool call with the simulator's verdict, the final text, the score and the evidence labels.

## What shows inference was real (repository evidence)

1. **Manifests.** `mode: real`, provider `cerebras`, base URL `https://api.cerebras.ai/v1`, model ID, and the
   request settings sent: `reasoning_effort: medium`, `max_completion_tokens: 4096`, temperature not sent.
2. **Trace model IDs.** All 666 + 649 + 216 trace files name the manifest's model. None is `mock-*`.
3. **Token usage.** Every successful call has nonzero provider-reported input and output tokens. Totals summed
   from the traces equal `usage.json` for every run. The mock provider reports 0 tokens
   (`agent/providers/mock_provider.py`).
4. **Model-specific behaviour.** Calls carry provider reasoning blocks, stored as length only. Final texts are
   free-form and varied. Behaviour differs between models in ways a rule-based mock would not produce: for
   example, tool calls written as text by GPT-OSS (32 of 648 follow-up trials) and never by Qwen (0 of 216).
5. **Timing and failures.** Call durations are seconds long. Trial timestamps span hours, under the provider's
   rate limits. Transient network failures were recorded and retried.
6. **Code path.** `agent/providers/__init__.py: make_provider` builds `CerebrasProvider` (a subclass of the
   OpenAI-compatible `GroqProvider`) when the config says `provider: cerebras`. `GroqProvider.create` calls
   `openai.OpenAI(api_key=..., base_url=...).chat.completions.create(...)` (`groq_provider.py`, around lines
   173-191). There is no silent fallback: an unknown provider raises an error, and the mock is built only when
   the config says `provider: mock`. Run IDs start with `real-` or `mock-`, and the runner keeps them apart.

## What is deterministic, and what is not

| Component | Real or simulated | Deterministic? | Evidence |
|---|---|---|---|
| Decision model (GPT-OSS 120B, Qwen 3.8 27B) | **Real**, hosted by Cerebras | No: no seed is sent, and the provider may change serving | traces, manifests |
| Memory retrieval (Mem0 + fastembed + Qdrant) | Real software, run locally; inputs frozen as snapshots | The model-visible input is fixed per scenario x condition | snapshots; `verification/retrieval_equivalence.json` |
| Purchasing simulator and policy engine | **Simulated** application (no real orders, suppliers or payments) | Yes | replay: 0 differences in 1,776 tool calls |
| Scorer (version 2) and evidence labels | Evaluator-only code; the ground truth is never shown to the model | Yes | re-scoring: 0 differences in 1,512 trials |
| Offline tests (`pytest`) | Fake providers and the mock model | Yes | `tests/`; none of their outputs is a research result |

The scorer cannot choose a model response. It runs after the model's actions, on the simulator's record of them
(`experiments/runner.py`, `score_trial(...)` after `run_agent(...)`). The replay shows the stored scores are
exactly what the scorer gives for the recorded actions. The model sees only `context` (system prompt, user
message, tool definitions). Ground truth is loaded separately and is never rendered into the context
(`agent/context.py`).

## Limits of this evidence

- **No provider response IDs.** `GroqProvider.create` returns the response ID in `ProviderResponse.extra`, but
  the runner does not save it in the trace. The traces therefore cannot be matched one-to-one against Cerebras's
  request logs. A future run should store `response_id` and the response headers.
- **No provider-side records in the repository.** No invoice, usage export or console screenshot. The
  account owners can look at the Cerebras console usage page for 3-4 December 2026. Any screenshot of it is
  retrospective evidence and must be labelled as such.
- **Costs are estimates.** `cost_usd` is computed by the harness from token counts and hand-entered prices. It is
  not an invoice.
- **Repository evidence can in principle be edited.** It is consistent and was committed by the authors. Git
  history, the hashes in `verification/evidence_manifest.csv` and the replay make silent edits detectable, but
  they cannot prove what happened on the provider's side.
- **One pilot used Groq, not Cerebras.** `real-pilot-dev01-20261203-160758` was a pre-freeze pilot on Groq, and it
  is excluded from all statistics.

## Reproduce this audit (no API key, no cost)

```powershell
.venv\Scripts\python scripts\audit_real_model_runs.py
```

It needs the evaluation fixture (`wmw fixtures --split evaluation`, offline) for the replay, and the dataset in
its frozen form; see `REPRODUCIBILITY.md` for line endings.
