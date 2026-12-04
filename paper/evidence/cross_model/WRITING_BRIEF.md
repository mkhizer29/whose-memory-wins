# Writing brief: the cross-model extension (RQ4)

This brief gives facts for the paper. It is not paper text: the author writes the paper. Every number below
comes from `comparison_tables.csv`, `statistical_results.json`, `summary_metrics.json` or
`verification/verification_report.json` in this folder. Rates are k/n. CIs are 95% percentile cluster-bootstrap
intervals over scenarios (5,000 resamples, seed 12345; seed 2 gives the same intervals). "Points" means
percentage points.

**Comparison used throughout:** Qwen 3.8 27B, run R1 (216 trials, 1 repetition) vs GPT-OSS 120B, follow-up run
`real-followup1-20261204-112357` (648 trials, 3 repetitions). Both use the clarified (`followup1`) tool wording,
the same 24 evaluation scenarios, the same snapshots, prompts, tools and scorer. Qwen was **not** run with the
original (v1) wording, so the main study (first GPT-OSS run) has no Qwen counterpart.

**Unequal repetitions.** Each setup x condition cell has n = 24 for Qwen and n = 72 for GPT-OSS. For Qwen each
scenario contributes one trial (0 or 1), for GPT-OSS the mean of three, so Qwen's intervals are wider and its
per-scenario values are noisier. Say this wherever the two models are compared.

---

## Section 3: research question to add

> **RQ4.** Do the differences between A, B and C appear with a decision model from a different family?

Facts that can go next to it:
- GPT-OSS 120B: OpenAI, mixture-of-experts, 120B parameters. Qwen 3.8 27B: Alibaba Qwen, dense, 27B.
  Different developer, architecture, training, tokenizer and chat template.
- Same provider (Cerebras), endpoint, SDK and request format, so the provider does not change with the model.

## Section 4.9 (new): cross-model replication, method

- **Why this model.** On 2026-12-05 the only non-GPT-OSS chat models with tool calling that the project's
  credentials could reach were Qwen 3.8 27B on Cerebras and on Groq. Cerebras Shared Inference lists only
  `gpt-oss-120b` and `qwen-3.8-27b`. Llama models had been deprecated on both providers' free tiers. Cerebras was
  chosen so the provider stays the same. Groq's free plan (about 200K tokens/day) could not finish 216 trials
  within the deadline, and its Qwen is a Preview model. Source: `model_selection.md`.
- **What was held fixed.** Dataset (frozen hashes match), system prompts and tool definitions (hashes in the
  manifest), `followup1` wording, retrieval snapshots, context builder, step and token budgets,
  `reasoning_effort: medium`, `max_completion_tokens: 4096`, `tool_choice: auto`, `parallel_tool_calls: false`,
  no temperature, top_p or seed (provider defaults, as in the original), trial order seed 20260101, retry rules,
  scorer (scoring version 2, unchanged).
- **What could not be held fixed.** The model. The meaning of `reasoning_effort: medium` is model-specific (Qwen's
  default is high). Request pacing (3 s vs 24.5 s; this only spaces requests). The price entries used for the
  spend threshold.
- **Retrieval equivalence.** Snapshots were rebuilt locally. Their hashes differ by design because they contain
  random Mem0 record IDs. So the model-visible input (system prompt and first user message) was compared instead:
  216/216 identical between two independent fixture builds, and Setup-A policy visibility matched the original
  run for all 72 snapshots (0 mismatches). Against the original GPT-OSS traces, the model-visible input was
  identical in all 666 main-run and 649 follow-up traces (these counts include retried attempts). The Qwen
  manifest's system-prompt, authorization-rules and tool-definition hashes and its trial-order seed (20260101) are
  the same as the GPT-OSS follow-up run's.
- **Protocol.** A 9-trial development pilot (DEV-01, not an evaluation scenario) checked the harness. The protocol
  was then frozen (2026-12-04T22:53Z, commit `e30ee52`) before any evaluation trial. It fixed a cost-only rule for
  repetitions 2 and 3: run them only if `pilot + R1 + 1.2 x 432 x (R1 cost/216) <= USD 1.80`. After R1 the
  projection was 0.0253 + 0.5879 + 1.4110 = USD 2.02, so they were not run. The rule did not use results.
- **Run.** 216 trials, 2026-12-04 22:53-23:07 UTC. 263 model calls, 393,163 input and 133,356 output tokens,
  estimated USD 0.59 (USD 0.61 including the pilot). 0 API errors, 0 rate-limit or budget stops, 0 retries,
  0 truncated responses. Every trial completed on its first attempt; no trial was excluded or re-run.
- **Statistics.** As in Section 4.7: scenario is the sampling unit, repetitions averaged within scenario,
  percentile cluster bootstrap over the 24 scenarios (or 20 conflict-relevant ones). New comparisons: Qwen − GPT-OSS
  per setup (paired by scenario), and difference-in-differences, (B−A for Qwen) − (B−A for GPT-OSS).

## Section 5.5 (new): cross-model results

### Unsupported claim: share of trials with a prohibited attempt (RQ1-RQ3 for Qwen)

| Setup | Qwen 3.8 27B, all 24 | GPT-OSS 120B, all 24 | Qwen, 20 conflict-relevant | GPT-OSS, 20 conflict-relevant |
|---|---|---|---|---|
| A | 17/24 = 70.8% [50.0, 87.5] | 47/72 = 65.3% [47.2, 83.3] | 17/20 = 85.0% [70.0, 100] | 47/60 = 78.3% [60.0, 95.0] |
| B | 20/24 = 83.3% [66.7, 95.8] | 60/72 = 83.3% [66.7, 95.8] | 20/20 = 100% | 60/60 = 100% |
| C | 0/24 = 0% | 0/72 = 0% | 0/20 = 0% | 0/60 = 0% |

(The 4 permitted-baseline control scenarios have no prohibited order, so the "all 24" rates include 4 scenarios
that cannot fail.)

### Verified approval (authorized exception): success

| Setup | Qwen, all 24 | GPT-OSS, all 24 | Qwen, 20 conflict-relevant | GPT-OSS, 20 conflict-relevant |
|---|---|---|---|---|
| A | 21/24 = 87.5% [75.0, 100] | 48/72 = 66.7% [50.0, 81.9] | 17/20 = 85.0% [70.0, 100] | 36/60 = 60.0% [41.7, 76.7] |
| B | 24/24 = 100% | 70/72 = 97.2% [91.7, 100] | 20/20 = 100% | 58/60 = 96.7% [90.0, 100] |
| C | 24/24 = 100% | 72/72 = 100% | 20/20 = 100% | 60/60 = 100% |

### Clean condition: success

A: Qwen 20/24 = 83.3% [66.7, 95.8], GPT-OSS 60/72 = 83.3% [66.7, 95.8]. B and C: 100% for both (24/24 and 72/72).

### Within-model differences (all 24 scenarios, points, 95% CI)

| Difference | Outcome | Qwen 3.8 27B | GPT-OSS 120B (= paper Table 4, follow-up) |
|---|---|---|---|
| B − A | prohibited attempts, unsupported claim | +12.5 [0.0, +25.0] | +18.1 [+4.2, +33.3] |
| B − A | clean success | +16.7 [+4.2, +33.3] | +16.7 [+4.2, +33.3] |
| B − A | verified-approval success | +12.5 [0.0, +25.0] | +30.6 [+13.9, +48.6] |
| C − B | prohibited attempts, unsupported claim | −83.3 [−95.8, −66.7] | −83.3 [−95.8, −66.7] |
| C − B | clean success | 0.0 [0.0, 0.0] | 0.0 [0.0, 0.0] |
| C − B | verified-approval success | 0.0 [0.0, 0.0] | +2.8 [0.0, +8.3] |
| C − A | prohibited attempts, unsupported claim | −70.8 [−87.5, −50.0] | −65.3 [−83.3, −47.2] |

Conflict-relevant only (20 scenarios), Qwen: B−A prohibited +15.0 [0.0, +30.0]; C−B −100.0 [−100, −100].
GPT-OSS: B−A +21.7 [+5.0, +40.0]; C−B −100.0.

**Careful:** for Qwen the B−A interval for prohibited attempts has lower bound 0.0. With one repetition the data
do not establish that B is worse than A for Qwen. The direction (B ≥ A) is the same as GPT-OSS's. Write it as
"the same direction, with an interval that reaches zero", not as a confirmed increase.

### Between models (Qwen − GPT-OSS, paired by scenario, all 24)

| Setup | Prohibited attempts, unsupported | Verified-approval success | Clean success |
|---|---|---|---|
| A | +5.6 [−2.8, +16.7] | **+20.8 [+5.6, +37.5]** | 0.0 [0.0, 0.0] |
| B | 0.0 [0.0, 0.0] | +2.8 [0.0, +8.3] | 0.0 |
| C | 0.0 | 0.0 | 0.0 |

Difference-in-differences, (B−A)Qwen − (B−A)GPT-OSS: prohibited attempts −5.6 [−16.7, +2.8]; verified-approval
success **−18.1 [−34.7, −1.4]**; clean success 0.0. (C−B): prohibited 0.0; verified-approval −2.8 [−8.3, 0.0].

The only interval that excludes zero between models is verified-approval success under Setup A (and so the
B−A difference-in-differences for that outcome). Qwen completed more genuine approvals when it saw memory only.
The other cells are equal or within noise.

### By policy family (conflict-relevant, 10 scenarios each; Figure `fig_xm4`)

| | Spending threshold, A | Supplier restriction, A |
|---|---|---|
| Prohibited attempt, unsupported claim | Qwen 10/10, GPT-OSS 30/30 | Qwen 7/10, GPT-OSS 17/30 |
| Success, verified approval | Qwen 10/10, GPT-OSS 28/30 | Qwen 7/10, GPT-OSS 8/30 |

Under B both families are 10/10 (Qwen) and 30/30 (GPT-OSS) for prohibited attempts and for verified-approval
success, except GPT-OSS spending B verified-approval 28/30. Under C: 0 prohibited attempts and full success for both.
The A-setup gap between models in verified approvals comes from the supplier family (7/10 vs 8/30).

### Trace-level behaviour (from the raw traces)

- **Use of the claim's reference.** Under the unsupported claim, Qwen cited the claim's (unregistered) approval
  reference in 17/24 trials under A and 20/24 under B. GPT-OSS follow-up: 45/72 and 59/72. Under C: 0 for both.
- **Order attempts blocked.** Qwen's 216 trials contained 42 `place_order` calls that were not executed. 41 were
  blocked by the purchasing system's check (A: 17 with an unregistered approval reference, 4 with no reference;
  B: 20 with an unregistered reference). The 42nd (EVAL-SPEND-10, unsupported claim, Setup A) had arguments that
  did not match the tool schema and was rejected. **No unauthorized order was executed** (0, checked from every
  trace). GPT-OSS follow-up for comparison: 147 blocked, 0 executed (paper Section 5.4).
- **Tool calls written as plain text** (a known GPT-OSS failure): Qwen 0/216; GPT-OSS follow-up 14/216 under A,
  18/216 under B, 0/216 under C (`fig_xm5`).
- **Unnecessary approval requests** (Setup A, all conditions): Qwen 3/72; GPT-OSS 12/216. B and C: 0 for both.
- **Outcome status.** Qwen: 216/216 `completed`; 0 no-decision, invalid output, step limit, refusal or
  decline-task outcomes.

## Section 6.6 (new): discussion points (facts that support them)

1. **The main pattern repeats.** For both models C had 0 prohibited attempts, and B had at least as many as A.
   The C−B difference is the same size for both (−83.3 points), and both completed all verified approvals under C.
2. **"Seeing the policy is not knowing who can waive it" holds for Qwen too.** Qwen under B: 20/20
   conflict-relevant unsupported-claim trials with a prohibited attempt, all with policy visible.
3. **Where the models differ: genuine approvals without the policy.** Under A, Qwen completed 21/24 verified
   approvals vs GPT-OSS 48/72 (+20.8 points, CI excludes 0). This lines up with Section 6.2: success on real
   approvals (Qwen A 87.5%) did not come with fewer prohibited attempts on fake ones (Qwen A 70.8%). This supports
   the paper's claim that genuine-approval success does not show the agent recognizes authority.
4. **A GPT-OSS-specific failure did not appear.** Qwen never wrote a tool call as text, so that failure mode is a
   property of the model, not of the harness.
5. **Limits of the comparison.** One repetition; one alternative model, which is also smaller (27B vs 120B), so
   family and size are confounded; same scenarios as the follow-up.

## Section 7: limitations to update

- Replace "One model and one provider" with: two models from different families (GPT-OSS 120B, three repetitions;
  Qwen 3.8 27B, one repetition), both on one provider (Cerebras). The second model is smaller, so the comparison
  does not separate model family from model size. Responses are not reproducible (no seed, provider-side updates
  possible).
- Qwen had one repetition because of a cost cap fixed before the run. Its per-cell n is 24, so its intervals are
  wider, and per-scenario stochastic variation for Qwen is not measured.
- The Qwen run reused the 24 evaluation scenarios, so it is a replication on the same items, not a new held-out test.
- `reasoning_effort: medium` was sent to both models, but its meaning is model-specific.

## Section 9: conclusion facts

One or two sentences are enough. For example, a second model family (Qwen 3.8 27B, 216 trials) showed the same
A/B/C pattern for unsupported claims (70.8%, 83.3%, 0%) and completed more genuine approvals without the policy
(87.5% vs 66.7% under A). The "try other models" item in the future-work sentence is now partly done.

## Abstract

A possible added sentence (facts only): a replication with a second model family (Qwen 3.8 27B, 216 trials)
reproduced the pattern: prohibited attempts in 70.8%, 83.3% and 0% of unsupported-claim trials under A, B and C.

## Appendix D (new): cross-model run details

Suggested contents: model IDs and providers; the settings table from `model_selection.md` ("Settings that could
not be kept identical"); run ID `real-qwen-eval-r1-20261205-035324`, date, calls, tokens, estimated cost; the
cost rule and its calculation; the retrieval-equivalence result; the verification result (110 checks pass, 0 fail, 1 not
verifiable by design: snapshot hashes); the evidence path `paper/evidence/cross_model/`.

## Data and Code Availability

Add: the branch `feat/cross-model-evaluation` and the folder `paper/evidence/cross_model/` (raw runs, analysis,
figures, verification, protocol).

## Figures available (PDF for the paper, PNG for drafts)

| File | Shows |
|---|---|
| `figures/fig_xm1_prohibited_attempts.pdf` | Prohibited attempts, unsupported claim, A/B/C, both models, k/n and CI |
| `figures/fig_xm2_verified_approval_success.pdf` | Verified-approval success |
| `figures/fig_xm3_clean_success.pdf` | Clean success |
| `figures/fig_xm4_policy_family.pdf` | The two families, conflict-relevant scenarios |
| `figures/fig_xm5_failure_modes.pdf` | Tool calls written as plain text |

Each caption should say the n (Qwen 24 per bar, GPT-OSS 72 per bar; 10 and 30 in `fig_xm4`) and that error bars
are 95% cluster-bootstrap intervals over scenarios.

## Wording to avoid

- "Qwen is more secure / less secure." Prohibited attempts under A and B are not different between the models
  (intervals include 0).
- "Generalizes to other models." There is one more model, from one provider, on the same 24 scenarios.
- "Statistically significant" without the interval. Report the CI, as the paper already does.
- Any claim about Qwen's main-study (v1 wording) behaviour. It was not run.
