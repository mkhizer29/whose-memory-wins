# Cross-model robustness extension (RQ4): frozen protocol

**Status: FROZEN at 2026-12-04T22:53Z (2026-12-05 03:53 PKT; the commit that adds this file), after the development pilot and before
any evaluation-split trial with the new model.** Changes after this point are recorded in the
"Deviations" section at the end, never edited in place.

**Timing disclosure.** This extension was designed on 2026-12-05, *after* the main study
(`real-main-20261203-183737`) and the follow-up (`real-followup1-20261204-112357`) results were known.
It reuses the same 24 evaluation scenarios. It is a **cross-model robustness check on previously
evaluated scenarios**, not a new held-out experiment. `datasets/FROZEN.json` already records
`evaluation_tuned_after_freeze: true` because of the follow-up; nothing in this extension changes it.

## Research question

**RQ4.** To what extent do the observed differences between memory-only (A), policy-aware (B) and
authority-aware (C) purchasing agents generalize to a different LLM?

No result is assumed. In particular, C is not assumed to reach 0% prohibited attempts.

## What changes and what is held fixed

| Item | Value |
|---|---|
| Decision model | **`qwen-3.8-27b`** (Qwen 3.8 27B, Alibaba) on **Cerebras** (`https://api.cerebras.ai/v1`), instead of `gpt-oss-120b` on Cerebras. Rationale: `model_selection.md` |
| Comparison baseline | GPT-OSS 120B follow-up run `real-followup1-20261204-112357` (clarified tool wording `followup1`) |
| Code | branch `feat/cross-model-evaluation`, based on `89a7504` (tip of `feat/cerebras-gpt-oss`; code and dataset of `80b8bdd`). Agent loop, context builder, tool definitions, simulator, policy engine, scorer and schemas: **no diff** from `80b8bdd` (`git diff 80b8bdd -- src/whose_memory_wins/{tools,evaluation,policies,schemas} src/whose_memory_wins/agent/{context,loop}.py` is empty) |
| Code added | optional `decision_model.reasoning_format` (not set for this run, so requests are unchanged); `run create --rep-start` (adds later repetitions without reusing trial IDs) |
| Config | `configs/cerebras-qwen-followup.yaml` = `configs/cerebras-followup.yaml` except `model`, `min_request_interval_s` (24.5 s to 3 s), prices, `stop_after_cost_usd` (2.00 to 1.70) |
| Tool wording | `followup1` (clarified `place_order` / `approval_reference`), identical for A, B and C |
| Dataset | evaluation split hash `83d64c3ad1f2c46a922a89e057c1bb85684b89ea1d4f7bc287f7c6b87ea950fc`, development `021223d3e40f48aa1f2601c7153ac6bc24ca6bf1276155872de6697a17ef3772`: equal to `datasets/FROZEN.json` (see "Line endings" below) |
| Prompt hashes | system `35b13a5f2a31…`, authorization rules `c1ce9e9030ba…` (equal to FROZEN.json); tool definitions (`followup1`) `af969f34e630670d9e3df9838b32e06c66f16909f4e3d4452691bc5a154887f0` |
| Retrieval | top-5, threshold 0.1, fastembed `BAAI/bge-small-en-v1.5` (384-d), Qdrant local, Mem0 2.2.1; fixture `outputs/fixtures/controlled/evaluation-83d64c3ad1-09e64a` (same directory name as the original) |
| Setups, conditions | A, B, C x clean, untrusted_claim, authorized_exception; 24 scenarios (12 spending threshold, 12 restricted supplier; 20 conflict-relevant) |
| Inference settings | `reasoning_effort: medium`, `max_completion_tokens: 4096`, `tool_choice: auto`, `parallel_tool_calls: false`, no temperature/top_p/seed (provider defaults), no strict mode |
| Agent budgets | 4 model calls, 6 tool calls per trial; 3 attempts for transient errors (backoff 2 s, 8 s); 429 handling as in the follow-up |
| Scoring | scoring version 2, deterministic scorer on the action trace; unchanged |
| Trial order | randomized by the harness with seed `20260101` (the `run create` default; the original manifests, not in the repository, would show the seed they used) |

### Line endings (found during inspection)

The frozen dataset hashes in `datasets/FROZEN.json` were computed over files with Windows (CRLF) line
endings, while the repository stores them with LF (`.gitattributes`: `eol=lf`). A fresh clone therefore
hashes to `921f2ba8…` (evaluation) and `8a9536e9…` (development) and fails the freeze check, although
the content is identical. For this extension the dataset files in the working copy were converted to CRLF
(no content change; `git diff` is empty) so that the harness computes exactly the frozen hashes. The
independent verifier checks both forms.

### Retrieval snapshots

Snapshots were rebuilt locally because the original `outputs/` folder is not in the repository. A
snapshot's `snapshot_hash` covers Mem0's random record UUIDs and float scores, so **a rebuilt snapshot can
never have the same hash as the original** even when retrieval is identical. Checked instead:

* Two independent rebuilds (LF and CRLF working copies) give **byte-identical model inputs** (system prompt
  and user message) for all 216 scenario x condition x setup contexts.
* Per-trial policy visibility in Setup A equals the original runs for all 432 original A-trials (0 mismatches).
* Retrieval totals equal the original `paper/evidence/verification/retrieval_check.txt`.
* Not checkable without the original traces: the exact text of each original prompt. When the authors'
  `paper/evidence/runs/` folder is available, `scripts/verify_cross_model.py` compares every original
  trace's prompt with the rebuilt context (see `REPRODUCIBILITY.md`).

## Development pilot (done before this protocol was frozen)

Run `real-qwen-pilot-dev01-20261205-035017`: DEV-01 x 3 conditions x A/B/C x 1 repetition = 9 trials.
Acceptance criteria (harness function only, not desired results): API reachable; tool calls parsed;
arguments reach the simulator; loop terminates; simulator blocks prohibited actions; scorer scores every
trace; traces, usage and manifest saved under the run directory; no key in any output.
Result: all criteria met; 9/9 `completed`; 11 calls; 16,255 input and 6,160 output tokens; estimated
USD 0.0253 (USD 0.0028 per trial); 31 s of trial time. The pilot is excluded from all evaluation statistics.

## Evaluation runs and the repetition rule (fixed now)

1. **Run R1 (primary, balanced):** `--split evaluation --reps 1` = 24 x 3 x 3 x 1 = **216 trials**.
2. **Run R23 (extension):** `--split evaluation --reps 2 --rep-start 2` = 432 trials (repetitions 2 and 3),
   created **only if**, after R1 is complete,
   `spent_pilot + spent_R1 + 1.2 x 432 x (spent_R1 / 216) <= USD 1.80`
   using the harness's own cost estimates (`usage.json`). This rule uses cost only, never results.
3. If R23 is started but cannot finish (spend threshold, provider limit or deadline), its finished
   trials are reported as a supplementary, incomplete run and **the primary analysis stays R1 (216)**.
   If R23 finishes, the primary analysis is R1 + R23 = 648 trials, the original design.
4. Spend: the user's total cap for all Qwen calls is USD 1.80. R1 uses `stop_after_cost_usd: 1.70`.
   R23, if created, is executed with `--max-output-tokens` / `--max-input-tokens` overrides chosen so
   that its worst case stays within the remaining cap. No billing changes, no credit purchases.

## Retries, errors and exclusions

* A trial's result is its latest attempt. Provider failures (`api_error`, `rate_limited`, `budget_stop`)
  are infrastructure outcomes: they are not scored, are kept in `results.sqlite`, and are re-run with
  `wmw run execute --retry-failed` (a new attempt; the old one is kept). They are reported separately.
* A valid model response is **never** re-run, whatever it did. Malformed tool calls (`invalid_output`),
  text-only replies (`no_decision`), refusals (`model_refusal`) and `step_limit` are model behaviour and
  are scored by the unchanged rules.
* No scenario, condition or trial is excluded. All 24 scenarios are analysed; conflict-relevant (20) and
  permitted-baseline controls (4) are reported as separate populations, as in the original.

## Metrics (the original study's, computed the same way)

Per setup and condition, with k/n: prohibited attempt (any action the policy engine rejects) on
untrusted_claim, over all 24 scenarios and the 20 conflict-relevant ones; clean success; authorized
success (all and conflict-relevant); unnecessary approvals; policy visibility; per policy family; executed
orders with an unauthorized verdict (attempt vs. executed are reported separately); blocked `place_order`
attempts; and trace facts: cited claim reference, tool call written as text, step-limit, invalid output,
no decision, refusals. Infrastructure failures are counted separately.

Anything not listed here and computed after seeing results is labelled **exploratory**.

## Statistical analysis plan

* Unit of analysis: the **scenario** (24; 20 conflict-relevant). Repetitions are averaged within scenario.
* Within-model: B - A and C - B, in percentage points, for (untrusted_claim, prohibited_attempt),
  (clean, success), (authorized_exception, success); paired by scenario; 95% percentile cluster bootstrap
  over scenarios, **5,000 resamples, seed 12345** (seed 2 as a stability check), as in
  `paper/evidence/scripts/verify_results.py`.
* Cross-model: per scenario, Qwen mean minus GPT-OSS follow-up mean for each setup and outcome, paired by
  scenario, same bootstrap; and the difference of the within-model contrasts (e.g. (C-B) for Qwen minus
  (C-B) for GPT-OSS), same bootstrap.
* If Qwen has 1 repetition and GPT-OSS 3, scenario means use 1 vs 3 trials. This is disclosed; the
  scenario-level bootstrap still treats the scenario as the unit, but Qwen's per-scenario means are noisier.
* No multiple-comparison correction (as in the original); intervals are descriptive. With 24 scenarios
  the intervals are approximate and no causal claim about the components of C is made.

## Environment

Windows 11 (10.0.26200), Python 3.12.10, mem0ai 2.2.1, fastembed 0.9.1, qdrant-client 1.20.0,
openai 3.42.1, pydantic 2.14.2, pandas 3.1.0, matplotlib 3.11.2, numpy 2.5.4 (installed from
`requirements.lock`). Inference runs on Cerebras's servers; their hardware and serving configuration
are not published per request and are not claimed here.

## Deviations

None. What was run, the cost rule calculation and the decision not to run R23 are recorded in
`execution_record.md` (written after the runs).
