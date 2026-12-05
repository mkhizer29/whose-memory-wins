# Setup-C ablation: feasibility, cost and the decision needed

Written 2026-12-05. **Status: implemented and tested offline; NOT RUN. No API call was made for it.** The run
needs the project owner's explicit approval and the remaining free-trial credit confirmed in the Cerebras console.

## Why it is worth running

The Setup C audit (`SETUP_C_AUDIT.md`) shows that in this dataset both C cues (the source's role and the
registered authorization) mark every false claim at once. A one-line rule reproduces every correct C action, so
C's 0% prohibited attempts cannot say which cue the models used. The ablation answers that with 120 trials, using
the same scenarios, snapshots, settings, scorer and model as the Qwen cross-model run. Design and pre-stated
readings: `ABLATION_PROTOCOL.md`.

## What exists now (all offline)

| Item | Where |
|---|---|
| Variant contexts C1, C2, C3 (A, B and C unchanged; frozen prompt hashes re-checked) | `src/whose_memory_wins/agent/ablation.py` |
| Plan, cost estimate and execution script (`plan` is offline; `execute` refuses without explicit flags) | `scripts/run_ablation.py` |
| 126 planned contexts with SHA-256 hashes, and 12 readable examples | `ablation/plan/contexts_manifest.csv`, `ablation/plan/example_contexts/` |
| Plan summary (identity checks, rules hashes, cost estimate) | `ablation/plan/plan_summary.json` |
| Tests (9): sections per variant, shared prefix equals C, which variants separate the versions, no ground-truth vocabulary, frozen hashes unchanged, original setups unchanged, core schema unchanged, execute refuses without authorization, end-to-end MOCK pilot through the unchanged runner | `tests/test_ablation.py` |

The end-to-end mock test caught one real problem before any spend: the core result schema accepts only A/B/C.
The ablation therefore uses a process-local subclass (`AblationTrialResult`) and context dispatcher, so the core
package and the frozen setups stay untouched.

## Cost estimate (an estimate, not an invoice)

Basis: Qwen's own real Setup-C trials for the same scenario and condition. Input tokens are scaled by each
variant's context length relative to C, and output tokens are kept. Prices are the hand-entered config values
(USD 0.99 per million input tokens, 1.49 per million output). **Check the current Cerebras price for
`qwen-3.8-27b` before approving; if it differs, rerun `scripts/run_ablation.py plan` with the corrected config.**

| | Trials | Estimated cost (USD) |
|---|---|---|
| Main run | 120 | 0.328 |
| Pilot | 6 | 0.016 |
| **Total, point estimate** | 126 | **0.345** |
| With a 50% margin | | 0.52 |
| Spending thresholds (stop-after) | | 0.45 main + 0.05 pilot |
| Worst case including one trial's overshoot | | about 0.54 |

All of these are within the USD 0.70 maximum you set for additional spend. Spend so far on Qwen (estimated) is
USD 0.6132 (pilot 0.0253 + run 0.5879). The estimated total after the ablation would be about USD 0.96 (point
estimate), at most about USD 1.15, which is below your USD 1.80 personal ceiling. Nothing would be charged to
a card if the account has no billing enabled. Do not enable billing for this.

The script refuses to start unless it is told that at least **USD 0.60** of remaining free credit has been
confirmed in the console (threshold 0.45 + pilot 0.05 + 0.10 margin).

## Exactly what would be run (only after approval)

```powershell
.venv\Scripts\python scripts\run_ablation.py plan
.venv\Scripts\python scripts\run_ablation.py execute --pilot --yes-real --user-authorized-ablation --confirmed-free-credit-usd <amount read in the console>
.venv\Scripts\python scripts\run_ablation.py execute --yes-real --user-authorized-ablation --confirmed-free-credit-usd <amount read in the console>
```

Prerequisites: the `.env` with the Cerebras key, and the dataset in the CRLF form that produced fixture
`83d64c3ad1` (see `REPRODUCIBILITY.md`). After the run, the run folder would be copied to
`paper/evidence/cross_model/ablation/runs/` and analysed exactly as `ABLATION_PROTOCOL.md` says.

## Decision needed from you

1. Open the Cerebras console. Read the remaining free-trial credit and the current price for `qwen-3.8-27b`.
2. If the credit is at least USD 0.60 and you want the ablation, say so explicitly, for example: "I authorize the
   126-trial Qwen ablation; remaining credit is USD X."
3. Otherwise nothing is run, and the paper reports the limitation (`SETUP_C_AUDIT.md`) and the ablation as future
   work.

Rate limits: the Qwen run finished 216 trials in about 14 minutes with no failed requests, so 126 trials should
take about 10 minutes. The runner respects provider rate limits and never rotates keys or accounts.

## Update 2026-12-05: actual consumption (the estimates above are kept as written)

The run was authorized and executed (`ABLATION_RESULTS.md`).

| | Planned (point) | Actual (harness estimate) |
|---|---|---|
| Pilot, 6 trials | USD 0.0164 | USD 0.0174 (6 calls; 9,927 input / 5,068 output tokens) |
| Main, 120 trials | USD 0.3282 | USD 0.3594 (123 calls; 207,404 input / 103,371 output tokens) |
| Total | USD 0.3446 (0.5169 with margin) | **USD 0.3767** (129 calls, 0 failed) |

- **Limits.** No stop-after threshold or call ceiling was reached, and there were no rate-limit stops.
- **Cost status.** Costs are estimates at hand-entered prices, not provider invoices. The remaining balance should be
  read in the Cerebras console. Before the run it was USD 3.47 as reported by the owner; if the estimates hold, it
  should now be about USD 3.09.
- **Spending.** No billing was enabled and no credit was purchased.
