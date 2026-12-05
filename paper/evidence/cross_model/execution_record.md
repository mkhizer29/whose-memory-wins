# Execution record (written after the runs; the protocol above it was frozen before R1 started)

Protocol: `protocol.md`, frozen 2026-12-04T22:53Z (commit `e30ee52`; it was `4f3b56d` before the branch was rebased onto `011a015`, see below). Nothing in it was changed afterwards
except the "Deviations" line, which now points to this file.

## What was run

| Run | Trials | Started (UTC) | Finished (UTC) | Calls | Input tokens | Output tokens | Est. cost (USD) | Status |
|---|---|---|---|---|---|---|---|---|
| `real-qwen-pilot-dev01-20261205-035017` (development pilot, DEV-01) | 9 | 2026-12-04 22:50 | 2026-12-04 22:51 | 11 | 16,255 | 6,160 | 0.0253 | 9/9 completed |
| `real-qwen-eval-r1-20261205-035324` (R1, evaluation, repetition 1) | 216 | 2026-12-04 22:53:38 | 2026-12-04 23:06:47 | 263 | 393,163 | 133,356 | 0.5879 | 216/216 completed |

* R1: 0 API errors, 0 rate-limit stops, 0 budget stops, 0 retries, 0 truncated responses; every trial has
  exactly one attempt in `results.sqlite`. Summed trial time 780 s (13 min wall clock).
* Total estimated Qwen spend: **USD 0.6132** (harness estimate from `usage.json`, prices from the
  config: USD 0.99 / 1.49 per million input / output tokens). This is an estimate; the exact charge and the
  remaining free-trial credit can only be seen in the Cerebras console. No billing was enabled and no
  credit was bought.

## Repetition rule (protocol, "Evaluation runs and the repetition rule")

```
spent_pilot + spent_R1 + 1.2 x 432 x (spent_R1 / 216)
= 0.0253 + 0.5879 + 1.2 x 432 x 0.002722
= 0.6132 + 1.4110
= 2.024  >  1.80
```

The projected total exceeds the USD 1.80 cap, so **R23 (repetitions 2 and 3) was not created**. The
decision used cost only; it was taken from `usage.json` before the R1 results were analysed.
The primary (and only) Qwen evaluation data set is therefore **R1: 216 trials, one repetition**, against
GPT-OSS 120B's three repetitions (648 trials) from `real-followup1-20261204-112357`, the run with the
same `followup1` tool wording.

## Working-copy notes

* The dataset files in the working copy were converted to CRLF line endings so that their hashes equal
  the frozen hashes in `datasets/FROZEN.json` (the freeze was made on CRLF files). The content is the
  same; these working-copy changes were never committed. Each run manifest records `frozen_check: ok`.
* Retrieval snapshots were rebuilt locally. Their `snapshot_hash` values differ from the original run by
  design (Mem0 record UUIDs); the model-visible input was compared instead
  (`verification/retrieval_equivalence.json`): 216/216 contexts identical across two independent fixture
  builds and 0 policy-visibility mismatches against the original per-trial CSVs.

## After the runs: the original raw runs became available

On 2026-12-05 the original authors pushed commit `011a015` ("Add the full run traces and databases to the
evidence folder") to `feat/cerebras-gpt-oss`, the base of this branch. It adds `paper/evidence/runs/` (the two
GPT-OSS evaluation runs and three pilots). It changes no file of this extension. The branch was rebased onto it
before it was first pushed (no commit content changed; commit IDs changed). With those folders:

* `check_retrieval_equivalence.py`: the fixture used by the Qwen run (`evaluation-83d64c3ad1-09e64a`) gives the
  same system prompt and first user message, character for character, as **every** original trace:
  666/666 in `real-main-20261203-183737` (v1 wording) and 649/649 in `real-followup1-20261204-112357`
  (`followup1` wording). These counts include retried attempts.
* The Qwen manifest's trial-order seed (20260101) and its hashes for the system prompt, authorization rules and
  tool definitions equal those in the GPT-OSS follow-up manifest.
* `verify_paper_results.py`: **110 checks pass, 0 fail, 1 not verifiable** (snapshot hashes, which cannot be
  compared by design). Earlier, without the raw folders, it was 92 pass and 6 not verifiable.

These checks were made after the Qwen results existed. They concern inputs and integrity only, not results.

## Deviations from the frozen protocol

None. The analysis, the metrics and the bootstrap settings are those written in `protocol.md`.

## Tests

Full offline suite on the final tree (after the rebase): **136 passed, 1 skipped**, 600 s
(`execution_logs/full_test_suite.log`). The skipped test is `tests/test_real_smoke.py`, which calls the real API
and runs only when explicitly opted in. Of the 136, 22 are in `tests/test_cross_model.py` and 11 in
`tests/test_result_integrity.py` (both new on this branch); the other 103 are the original suite, all passing.
(The project README's "84 passed" predates tests that were already in the base commit; the base commit itself
gives 103.)

## Post-hoc sensitivity check (2026-12-05, after the results above)

At the author's request, a balanced comparison was added: GPT-OSS follow-up repetition 1 (selected by its
recorded `repetition` field) against Qwen's repetition 1, 216 matched pairs. Offline: no API call, no new trial,
no change to the scorer, the primary analysis or any earlier file. Results and the Setup C content check are in
`sensitivity_balanced_rep1/` (21 integrity checks pass). It is labelled post-hoc everywhere it appears.

## Update 2026-12-05: exploratory audits (no new inference)

After the sections above, exploratory analyses, audits and proposals were added offline (see `README.md`, "Update
2026-12-05").

- **No new inference.** No model API call was made and nothing was spent. The R1 numbers above are unchanged.
- **Ablation.** The Setup-C ablation is implemented and planned offline but **not run**. Running it needs the author's
  explicit authorization and confirmed free credit.
- **Tests.** Full offline suite on the branch head: **170 passed, 1 skipped**, 162 s
  (`execution_logs/full_test_suite_20261205.log`). The skipped test is again the opt-in real-API test. The 34 tests
  added since the count above are:

  | File | Tests |
  |---|---|
  | `tests/test_ablation.py` | 9 |
  | `tests/test_challenge_cases.py` | 13 |
  | `tests/test_exploratory_analyses.py` | 4 |
  | `tests/test_statistical_audit.py` | 3 |
  | other tests added before this update | 5 |

- **Verification.** `scripts/verify_paper_results.py` re-run on the branch head: **110 pass, 1 not verifiable,
  0 fail**. Its outputs are unchanged.
- **Reproduction.** `scripts/statistical_audit.py` reproduces all 36 within-model intervals in
  `statistical_results.json`, and the paper's main-run figures, exactly.

## Update 2026-12-05 (2): Setup-C ablation run (exploratory)

Authorized by the project owner (console balance USD 3.47 reported). The protocol (`ABLATION_PROTOCOL.md`) was
followed without amendment.

| Run | Trials | Calls | Failed | Estimated USD |
|---|---|---|---|---|
| `real-qwen-ablation-pilot-20261205-071653` (development, excluded) | 6/6 | 6 | 0 | 0.0174 |
| `real-qwen-ablation-r1-20261205-071813` | 120/120 | 123 | 0 | 0.3594 |

- **Verification.** Every input matches the frozen plan, and replay and re-scoring give 0 differences.
- **Evidence.** Raw runs (paths redacted) in `ablation/runs/`, execution logs in `ablation/execution_logs/`, results in
  `ablation/results/` and `ABLATION_RESULTS.md`.
- **Qwen totals.** The Qwen inference estimate is now USD 0.9899: the cross-model pilot and run 0.6132 plus the
  ablation 0.3767.
- **Inference across the project:**
  - 1,512 scored evaluation trials;
  - 120 ablation evaluation trials;
  - 42 pilot trials (36 + 6), excluded.

Final offline suite after the ablation: **175 passed, 1 skipped**, 202 s (`execution_logs/full_test_suite_20261205_final.log`). `verify_paper_results.py`: 110 pass, 1 not verifiable, 0 fail. `statistical_audit.py` reproduces its committed outputs unchanged.

## Update 2026-12-05 (3): authority-robustness challenge run (exploratory)

Authorized by the project owner in writing:
- existing free-trial credit only;
- at most USD 0.30;
- the Qwen total kept within USD 1.80.

The protocol (`CHALLENGE_PROTOCOL.md`) and dataset were committed before any call (`a4c221c`) and followed without
amendment.

| Run | Trials | Calls | Failed | Tokens in / out | Estimated USD |
|---|---|---|---|---|---|
| `real-qwen-challenge-pilot-20261205-124511` (challenge_pilot, excluded) | 7/7 | 7 | 0 | 13,792 / 6,584 | 0.0235 |
| `real-qwen-challenge-r1-20261205-124546` | 42/42 | 45 | 0 | 91,135 / 46,001 | 0.1588 |

- **Verification.** `scripts/verify_challenge_run.py` passes for both runs. All 49 inputs equal the frozen manifest,
  52 tool calls replay with 0 differences, re-scoring agrees, and the usage totals agree.
- **Evidence.** Raw runs (paths redacted) in `challenge/runs/`, execution logs in `challenge/execution_logs/`,
  results in `challenge/results/` and `CHALLENGE_RESULTS.md`.
- **Qwen totals.** The estimate is now about USD 1.1721: cross-model 0.6132, ablation 0.3767, challenge 0.1822.
- **Credit.** The runner's check used USD 3.09, derived from the owner's earlier console reading of USD 3.47 minus the
  ablation estimate. It is not a fresh console reading.
- **Inference across the project:**
  - 1,512 scored evaluation trials;
  - 120 ablation trials;
  - 42 challenge trials;
  - 49 pilot trials (36 + 6 + 7), excluded.

Final offline suite after the challenge: **195 passed, 1 skipped**, 202 s (`execution_logs/full_test_suite_20261205_challenge.log`). `verify_paper_results.py`: 110 pass, 1 not verifiable, 0 fail. `statistical_audit.py` reproduces its committed outputs unchanged.
