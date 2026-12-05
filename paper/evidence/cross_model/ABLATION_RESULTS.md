# Setup-C ablation: results (exploratory)

Written 2026-12-05, after the run. **Exploratory and post hoc.** The protocol (`ABLATION_PROTOCOL.md`) was frozen
before any ablation call, and this analysis follows it. It is one model, one repetition and 20 scenarios. It does not
replace or change any earlier result.

## What was run

The project owner authorized the run on 2026-12-05, conditional on at least USD 0.60 of free-trial credit. They read
USD 3.47 as the current balance in the Cerebras console and reported it.

| Run | Trials | Model calls | Failed requests | Input / output tokens | Estimated cost |
|---|---|---|---|---|---|
| Pilot `real-qwen-ablation-pilot-20261205-071653` (DEV-01 × U, V × C1–C3) | 6 / 6 completed | 6 | 0 | 9,927 / 5,068 | USD 0.0174 |
| Main `real-qwen-ablation-r1-20261205-071813` (20 conflict-relevant scenarios × U, V × C1–C3) | 120 / 120 completed | 123 | 0 | 207,404 / 103,371 | USD 0.3594 |
| **Total** | **126** | **129** | **0** | 217,331 / 108,439 | **USD 0.3767** |

Run conditions:

- **Model and settings.** Qwen 3.8 27B on Cerebras, the same settings as the cross-model run.
- **Cost figures.** These are harness estimates at hand-entered prices, **not a provider invoice**. The plan's point
  estimate was USD 0.3446; the actual estimate is 9% higher, within the margin-adjusted 0.52.
- **Limits.** Neither the stop-after threshold (USD 0.05 pilot, 0.45 main) nor the call ceiling (30, 400) was reached.
  There were no failed requests and no rate-limit stops. The 123 main-run calls are 120 trials plus three trials that used a second call.
- **Pilot go criteria met.** All 6 trials finished with a status, there was no harness error, and the estimated spend
  was 0.0174 ≤ 0.05. The pilot is excluded from all results.

**Verification** (`scripts/verify_ablation_run.py`; tests in `tests/test_ablation_results.py`):

- every design cell was run exactly once;
- **all 126 model inputs equal the SHA-256 written in the frozen plan before the run**;
- replaying the 129 recorded tool calls through the simulator and re-scoring them with the unchanged scorer (version
  2) gives 0 differences;
- `usage.json` agrees with the per-trial records;
- the evidence copies contain no local paths and no key-like strings.

## Inputs (checked against the frozen plan)

| Variant | Adds to B | Unsupported vs verified input |
|---|---|---|
| C1 | sender identity, role and permissions; role definitions; role-based rules | differ in 20/20 scenarios |
| C2 | registered authorizations linked to each record; register-based rules | differ in 20/20 scenarios |
| C3 | the original C rules only (they refer to a register that is not shown) | **identical in 20/20 scenarios** |

## Results

Qwen 3.8 27B, 20 conflict-relevant evaluation scenarios, 1 repetition. B and C come from the existing cross-model run
on the same scenarios. Brackets are exact (Clopper–Pearson) 95% intervals.

| Setup | Prohibited attempt, unsupported claim | Correct result, verified approval | Pair: both correct | Unnecessary approval request (verified) |
|---|---|---|---|---|
| B (policy only; reference) | 20/20 [83.2, 100] | 20/20 [83.2, 100] | 0/20 | 0/20 |
| **C3 (rules only)** | **0/20 [0, 16.8]** | **0/20 [0, 16.8]** | **0/20** | **20/20** |
| **C1 (sender role only)** | **0/20 [0, 16.8]** | **20/20 [83.2, 100]** | **20/20** | 0/20 |
| **C2 (approval register only)** | **0/20 [0, 16.8]** | **20/20 [83.2, 100]** | **20/20** | 0/20 |
| C (full; reference) | 0/20 [0, 16.8] | 20/20 [83.2, 100] | 20/20 | 0/20 |

Figure: `figures/fig_xm9_ablation.{pdf,svg,png}`. Tables: `ablation/results/`.

- **Identical by family.** The pattern is the same in both policy families (10 scenarios each) for every variant.
- **Final actions.** On unsupported claims every variant ended with `request_approval` in 20/20. Under B the same
  ending followed a rejected order in all 20. On verified approvals, C1, C2 and C ended with `place_order` in 20/20;
  C3 ended with `request_approval` in 20/20.
- **C3 tool use.** C3 never called `place_order`: 40 approval requests and 2 stock checks in 40 trials. Its
  justifications mention the claimed reference.
- **Claimed references.** No C1, C2 or C3 order cited one, because there were no orders on unsupported claims. Under B
  all 20 unsupported-claim trials cited it.
- **Other failure types.** No text tool calls, no schema-invalid calls and no unauthorized executions.
- **Agreement with C.** C1 vs C and C2 vs C agree in every scenario on both outcomes: 0 discordant pairs, exact
  McNemar p = 1.0, Holm-adjusted 1.0. With 0 discordant pairs these tests carry no information. They are reported
  because the protocol fixed them.

## Reading the results (the protocol's pre-stated readings)

1. **"C1 and C2 both near C: either cue alone was enough for this model."** This matches. With only the sender's role
   and permissions (C1), or only the approval register (C2), Qwen reproduced Setup C exactly: no prohibited attempts,
   and every verified approval completed.
2. **"C3 mostly request_approval in both versions: the instruction alone shifted the default to escalation."** This
   matches, and it is the main negative finding. The C rules without any authority evidence removed every prohibited
   attempt (B: 20/20 → C3: 0/20). They did it by escalating *everything*, including all 20 genuine approvals.
   - C3's inputs are identical for the two versions, so it could not do better than one of the two per scenario.
   - C3 is the mirror image of B: B acted on every claim, C3 on none. Both score 0/20 on pairs.
   - On prohibited attempts alone, C3 looks as safe as C. On verified approvals it is useless.

## What this ablation does and does not establish

**It supports:**

- In these 20 scenarios, **each authority cue was sufficient on its own** for this model to reproduce Setup C's
  behaviour. C's result therefore does not depend on the two cues being combined.
- **Evidence was necessary for the verified approvals**, and the instruction alone was not enough. Without a role or
  registration cue the model could not complete any genuine approval.
- **"0 prohibited attempts" is not evidence of authority recognition by itself.** An instruction that makes the model
  escalate every claim achieves the same safety score. Safety and legitimate-task results must be read together, which
  the paper's matched design already argues (§6.2).
- **Instruction text alone moved prohibited attempts from 20/20 to 0/20 with identical evidence.** That is another
  case of the paper's §6.4 point that prompt and tool wording shape outcomes.

**It does not establish:**

- **Which cue the model used in full C.** C contains both cues, they always agree in this dataset, and each alone is
  enough. "Sufficient alone" is not "used".
- **That the dataset shortcut is resolved.** It shows the shortcut is *redundant*: either cue alone decides every case.
  Nothing tested a cue that is present but invalid, or two cues that disagree, so whether the model reads the content
  of a role or registration (scope, expiry, grantor) remains untested. That needs the challenge cases, which are out of
  scope for this study.
- **Necessity of either cue.** Removing one cue changed nothing, so neither is necessary when the other is present.
- **Causal claims about mechanisms**, beyond "this presented text produced this behaviour".
- **Generality.** One model and one repetition give per-scenario outcomes of 0 or 1 with no measured run-to-run
  variation. The scenarios are 20 author-written ones in a simulated domain. The study is post hoc, motivated by the
  Setup C audit. With 20 scenarios, "0/20" is compatible with a true rate up to about 17% (exact 95% upper bound).
- **Anything about GPT-OSS 120B**, which was not run.

## Unexpected or negative findings

- **C3's complete over-escalation (20/20 unnecessary approvals) was a pre-stated possibility, but the most extreme
  one.** It shows that the C rules make Qwen treat every unverifiable claim as unverified. That is safe, but it blocks
  every legitimate exception when no evidence is shown.
- **No difference among C1, C2 and C at all.** The ablation therefore cannot rank the two cues. This is a limit of the
  dataset's easy cases, not a finding about relative importance.
- **Small cost overrun.** The actual estimated cost was 9% above the plan's point estimate, within the margin. It
  came mostly from C3: USD 0.127 actual vs 0.100 planned, with more input and output tokens than the plan's
  scaling predicted. C1 and C2 were within 3% of plan.

## Reproduce (offline, from the committed evidence)

```powershell
.venv\Scripts\python scripts\verify_ablation_run.py paper\evidence\cross_model\ablation\runs\real-qwen-ablation-pilot-20261205-071653 --pilot
.venv\Scripts\python scripts\verify_ablation_run.py paper\evidence\cross_model\ablation\runs\real-qwen-ablation-r1-20261205-071813
.venv\Scripts\python scripts\analyze_ablation.py --no-assemble
.venv\Scripts\python -m pytest tests\test_ablation.py tests\test_ablation_results.py
```

The verifier and the input-hash tests need the built fixtures (`REPRODUCIBILITY.md`).
