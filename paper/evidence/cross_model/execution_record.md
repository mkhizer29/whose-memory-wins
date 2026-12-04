# Execution record (written after the runs; the protocol above it was frozen before R1 started)

Protocol: `protocol.md`, frozen 2026-12-04T22:53Z (commit `4f3b56d`). Nothing in it was changed afterwards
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
  builds and 0 policy-visibility mismatches against the original per-trial CSVs. A comparison with the
  original traces was not possible because the original raw run folders are not in the repository.

## Deviations from the frozen protocol

None. The analysis, the metrics and the bootstrap settings are those written in `protocol.md`.
