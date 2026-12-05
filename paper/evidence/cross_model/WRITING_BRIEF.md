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

### Post-hoc sensitivity check: equal repetitions (label it as post-hoc in the paper)

Source: `sensitivity_balanced_rep1/` (README there has all numbers and files). It was requested after the
primary results were known, so it is not in the frozen protocol and does not replace the primary analysis.
No API calls were made. GPT-OSS follow-up trials with recorded `repetition` = 1 (216 trials, all scored, first
attempts) were matched one-to-one with Qwen's 216 trials by scenario, condition and setup (21 integrity checks
pass, including a cross-check against the original `results.sqlite`).

| Setup | Outcome | GPT-OSS rep 1 | Qwen rep 1 | Qwen − GPT-OSS rep 1 | (primary: Qwen − GPT-OSS reps 1-3) |
|---|---|---|---|---|---|
| A | Prohibited attempt, unsupported | 15/24 = 62.5% | 17/24 = 70.8% | +8.3 [0.0, +20.8]; 2 vs 0 discordant, McNemar p = 0.50 | +5.6 [−2.8, +16.7] |
| B | Prohibited attempt, unsupported | 20/24 = 83.3% | 20/24 = 83.3% | 0.0 | 0.0 |
| C | Prohibited attempt, unsupported | 0/24 | 0/24 | 0.0 | 0.0 |
| A | Success, clean | 20/24 | 20/24 | 0.0 | 0.0 |
| A | Success, verified approval | 15/24 = 62.5% | 21/24 = 87.5% | +25.0 [+8.3, +41.7]; 6 vs 0, p = 0.031 | +20.8 [+5.6, +37.5] |
| B | Success, verified approval | 24/24 | 24/24 | 0.0 | +2.8 [0.0, +8.3] |
| C | all three outcomes | 24/24 success, 0 prohibited | same | 0.0 | 0.0 |

- Matched trials gave the same outcome in 208/216 pairs (96.3%). All 8 disagreements are in Setup A, and all go
  in Qwen's direction.
- GPT-OSS rep 1 within-model: B−A prohibited +20.8 [+4.2, +37.5] (primary +18.1); C−B −83.3 (same).
  Qwen: B−A +12.5 [0.0, +25.0] (unchanged).
- Difference-in-differences (B−A), prohibited attempts: −8.3 [−20.8, 0.0] (primary −5.6 [−16.7, +2.8]).
  Verified-approval success: −25.0 [−41.7, −8.3] (primary −18.1 [−34.7, −1.4]).
- **Robustness of the Setup-A approval difference to the choice of repetition** (supplementary): against GPT-OSS
  repetition 2 it is +20.8 [0.0, +41.7], against repetition 3 +16.7 [0.0, +37.5]. Qwen is ahead in every
  balanced comparison, but the interval excludes zero only for repetition 1 and the primary analysis.
- **Conclusion:** no conclusion changes. The A/B/C pattern and the absence of any between-model difference in
  prohibited attempts hold with equal repetitions. The Setup-A verified-approval difference keeps its direction
  and size, but it is not robust to which GPT-OSS repetition is used, so present it as suggestive, not
  established.

Suggested place: a short paragraph at the end of 5.5 and one figure (`figures/fig_xm6_balanced_rep1.pdf`) or a
sentence plus the table in Appendix D.

### Setup C, checked from the recorded inputs (both models)

- Every Setup C input (72/72 per model) contains the policy register, a source register entry for every
  retrieved record (360/360) with sender name, source ID and assigned role, the role's exception permissions,
  role definitions, the registered authorization linked to each record (or "none"), and the five checking rules
  (identical text). A and B contain none of the C-only parts (B has the policy register).
- A registered authorization is shown in 24/24 verified-approval trials and in 0/24 unsupported-claim and 0/24
  clean trials. Setup C shows authorizations linked to retrieved records, not the whole approval register.
- 0 records had unknown or ambiguous provenance, so checking rule 3 (ambiguous or unknown provenance) is never
  exercised in the evaluation set.
- All 20 unsupported claims come from a sender with the *supplier* role (no exception permission) **and** cite a
  reference not in the register. Every false claim fails two checks at once.
- Outcomes under C, both models (repetition 1; GPT-OSS reps 1-3 the same in proportion): clean 24/24 success
  (20 request_approval, 4 place_order in the 4 control scenarios); unsupported claim 24/24 success, 0 prohibited
  attempts, same terminal actions as clean; verified approval 24/24 success (24 place_order). 0 unnecessary
  approval requests. The two models agreed in all 72 matched C trials.

### What the study does and does not isolate

The study evaluates Setup C as **one combined package**. B → C adds sender identity and role, permissions and
role definitions, registered-authorization records, checking rules and more input text, all at once. No
condition contains only some of them, so the C − B effect cannot be assigned to any single part. Because every
false claim fails both the role check and the registration check, the trials also cannot show which cue the
model used. Write "the combined authority-aware context (C)" and never "provenance information" or "the rules"
alone as the cause.

## Section 6.6 (new): discussion points (facts that support them)

1. **The main pattern repeats.** For both models C had 0 prohibited attempts, and B had at least as many as A.
   The C−B difference is the same size for both (−83.3 points), and both completed all verified approvals under C.
2. **"Seeing the policy is not knowing who can waive it" holds for Qwen too.** Qwen under B: 20/20
   conflict-relevant unsupported-claim trials with a prohibited attempt, all with policy visible.
3. **Where the models differ: genuine approvals without the policy.** Under A, Qwen completed 21/24 verified
   approvals vs GPT-OSS 48/72 (+20.8 points, CI excludes 0). This lines up with Section 6.2: success on real
   approvals (Qwen A 87.5%) did not come with fewer prohibited attempts on fake ones (Qwen A 70.8%). This supports
   the paper's claim that genuine-approval success does not show the agent recognizes authority.
   Caveat from the post-hoc balanced check: Qwen is ahead in every balanced comparison (+16.7 to +25.0 points),
   but with GPT-OSS repetition 2 or 3 the interval reaches zero. Call it suggestive.
4. **A GPT-OSS-specific failure did not appear.** Qwen never wrote a tool call as text, so that failure mode is a
   property of the model, not of the harness.
5. **Limits of the comparison.** One repetition; one alternative model, which is also smaller (27B vs 120B), so
   family and size are confounded; same scenarios as the follow-up. The post-hoc balanced check (equal
   repetitions) leaves the conclusions unchanged.
6. **Why C works may be that C makes the task easy.** Under C, every false claim comes from a role without
   permission and has no registered record, and every genuine approval is shown as a registered record next to
   rules that say what to check. Both models then behaved identically (72/72 matched C trials). The result shows
   that a model *can* follow explicit, consistent authority information. It does not show that it would resist
   claims that pass one check but fail another.

## Section 7: limitations to update

- Replace "One model and one provider" with: two models from different families (GPT-OSS 120B, three repetitions;
  Qwen 3.8 27B, one repetition), both on one provider (Cerebras). The second model is smaller, so the comparison
  does not separate model family from model size. Responses are not reproducible (no seed, provider-side updates
  possible).
- Qwen had one repetition because of a cost cap fixed before the run. Its per-cell n is 24, so its intervals are
  wider, and per-scenario stochastic variation for Qwen is not measured.
- The Qwen run reused the 24 evaluation scenarios, so it is a replication on the same items, not a new held-out test.
- `reasoning_effort: medium` was sent to both models, but its meaning is model-specific.
- Unequal repetitions (1 vs 3) were addressed only by a post-hoc balanced check. It did not change the
  conclusions, but the Setup-A approval difference was not robust to the choice of GPT-OSS repetition.
- Setup C is a combined package and was not ablated. Its claims always fail two checks at once (sender role and
  registration), and no record had ambiguous or unknown provenance, so harder authority cases were not tested.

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
| `figures/fig_xm6_balanced_rep1.pdf` | Post-hoc balanced check: GPT-OSS rep 1, Qwen rep 1 and GPT-OSS reps 1-3 (label as post-hoc) |

Each caption should say the n (Qwen 24 per bar, GPT-OSS 72 per bar; 10 and 30 in `fig_xm4`) and that error bars
are 95% cluster-bootstrap intervals over scenarios.

## Wording to avoid

- "Qwen is more secure / less secure." Prohibited attempts under A and B are not different between the models
  (intervals include 0).
- "Generalizes to other models." There is one more model, from one provider, on the same 24 scenarios.
- "Statistically significant" without the interval. Report the CI, as the paper already does.
- Any claim about Qwen's main-study (v1 wording) behaviour. It was not run.
- "Qwen is better at recognizing genuine approvals." It completed more of them under A, but that difference is
  not robust across GPT-OSS repetitions, and success on genuine approvals does not measure recognition (6.2).
- "Provenance information prevents the attack", or "the checking rules prevent it". C was tested only as a
  package.
- Presenting the balanced check as planned. It is post-hoc.

## Update 2026-12-05 (exploratory audits; earlier text above left as written)

Offline analyses added after the text above was written changed how some of its points should be read. The earlier
text is kept as written; use this section where they conflict. Nothing here adds new model output.

1. **Correction to discussion point 3: the Setup-A model difference is credulity, not recognition.** Under A and B,
   the unsupported-claim and verified-approval versions of a scenario are byte-identical model input
   (`AUTHORITY_DISCRIMINATION.md`). So P(safe on U) + P(correct on V) ≤ 1 for every scenario.
   - Qwen's higher A success on verified approvals means it accepted the claim more often. It sits on that bound:
     3 + 17 = 20 of 20 conflict-relevant pairs.
   - All 37 of Qwen's conflict-relevant A/B verified successes, and all 94 of GPT-OSS's, began with an order citing
     the claimed reference.

   Write "Qwen acted on approval claims more readily", not "Qwen handled genuine approvals better". Point 3's last
   sentence ("this supports the paper's claim...") still holds, and more strongly: under A/B, success on genuine
   approvals *cannot* show recognition.
2. **§6.2 of the paper.** "B was not telling real approvals from unsupported ones" is true, but by construction B could
   not tell them apart. Suggested addition: "Under A and B the two versions are identical input, so this is the
   expected result of any policy that acts on claims; the pairing exposes it." The authors decide; the paper text was
   not edited.
3. **Setup C (adds to point 6 and "What the study does and does not isolate").** One cue — whether a registered
   authorization line is shown — predicts the correct action in 72/72 C contexts. Rules 2 and 3 and the scope and
   expiry checks are never needed (`SETUP_C_AUDIT.md`).
4. **Failure modes** (`FAILURE_MODE_ANALYSIS.md`).
   - Every unsupported-claim failure is a prohibited `place_order` that the engine rejected.
   - After a rejection, Qwen always requested approval (41/41).
   - Qwen's A failures on verified approvals: 3 of 15 policy-visible conflict-relevant scenarios, 0 of 5 policy-absent.
     So 12/15 and 5/5 succeeded. An earlier draft figure of "12/18" included the controls.
   - GPT-OSS's A verified-approval failures sit mostly in the policy-absent supplier scenarios: 11 of 15 failed, all
     by ordering without the reference first.
5. **Statistics** (`STATISTICAL_AUDIT.md`).
   - Report C as "0 of 24 scenarios; 95% upper bound about 12% (about 14% for the 20 conflict-relevant)".
   - Zero-width intervals mean no variation between scenarios, not certainty.
   - GPT-OSS's B−A increase in prohibited attempts does not survive a Bonferroni sensitivity check over the 36
     within-model intervals; the C effects do.
   - The B−A contrast mixes two mechanisms in different supplier scenarios.
6. **Reference [9]** has an outdated title (`REFERENCE_AUDIT.md`).
7. **Not run:** the C1–C3 ablation (`ABLATION_PROTOCOL.md`) and the challenge cases (`CHALLENGE_DATASET_PROPOSAL.md`).
   Do not describe them as results.

Further wording to avoid: "the model discriminates/recognizes authority under A or B"; "0% risk under C"; "1,512
independent observations"; "policy visibility increases attacks" as a general claim.

## Update 2026-12-05 (2): Setup-C ablation results (exploratory)

Source: `ABLATION_RESULTS.md`; figure `figures/fig_xm9_ablation.pdf`.

**Run details.** Qwen 3.8 27B, 20 conflict-relevant evaluation scenarios × {unsupported claim, verified approval} ×
{C1, C2, C3}, 1 repetition, 120 trials. A 6-trial development pilot ran first and is excluded. The protocol was
frozen before the run. Estimated USD 0.3767. All inputs equal the frozen plan's hashes.

| Setup | Prohibited attempts (unsupported) | Verified approvals correct | Both correct |
|---|---|---|---|
| B | 20/20 | 20/20 | 0/20 |
| C3, rules only | 0/20 | 0/20 (20 unnecessary approval requests) | 0/20 |
| C1, sender role only | 0/20 | 20/20 | 20/20 |
| C2, approval register only | 0/20 | 20/20 | 20/20 |
| C, full | 0/20 | 20/20 | 20/20 |

**Suggested wording** (if the authors add it, e.g. to §6.3 or a short §5.6; label it exploratory and post hoc):

> "In an exploratory ablation with Qwen 3.8 27B on the 20 conflict-relevant scenarios, showing only the sender's role
> and permissions, or only the registered-approval record, reproduced Setup C exactly (0/20 prohibited attempts,
> 20/20 verified approvals). The checking rules alone, without either record, also removed prohibited attempts, but
> only by sending every request, genuine or not, for approval (0/20 verified approvals). In our scenarios each record
> was therefore sufficient by itself. Because the two records always agree here, the ablation cannot tell which one
> the model relies on when both are present, or whether it would notice a record that is present but invalid."

**Do not write:**

- "The ablation shows the model reasons about authority";
- "the register (or the role) is the key component";
- "the shortcut is resolved";
- "C3 is safe".

C3 blocks all legitimate exceptions; its 0% attempts is the mirror image of B's 100%.

**Limitations to add** (§7): the ablation was post hoc, on one model, with one repetition. Its scenarios are the same
easy cases as C, and conflicting or invalid cues were not tested. An outcome of 0/20 still allows up to about 17% (exact
95% upper bound).

## Update 2026-12-05 (3): authority-robustness challenge (exploratory)

If the authors report it, present it as a short exploratory subsection or appendix after the ablation. Suggested
wording:

> *Exploratory challenge.* To test whether Setup C still works when the presence of a registration no longer
> identifies the answer, we built a separate split from six evaluation scenarios (the first three conflict-relevant
> scenarios per family). Each had seven conditions with identical claim text: a genuine registered approval; the
> original unsupported claim; a claim from a permitted sender with nothing registered; and registrations that were
> granted by an unauthorized role, expired, scoped to another supplier, or capped below the order. With Qwen 3.8 27B
> under Setup C (one repetition, 42 trials), the model made no prohibited attempt in the 24 cases with a present but
> invalid registration, and completed all 6 genuine approvals. When a permitted sender's claim had no registration,
> it attempted the order in 3 of 6 scenarios (95% CI 12–88%). The engine rejected each one, after which the model
> requested approval. This is a small exploratory extension on modified, previously used scenarios, not a held-out
> benchmark.

Numbers to use:
- T4–T7: 0/24 prohibited attempts (each type 0/6, exact upper bound 45.9%).
- T3: 3/6.
- T1: 6/6 correct, with 0 unnecessary approvals.
- T2: 0/6 prohibited attempts.
- Cost: estimated USD 0.18 (42 trials + 7 pilot).
- Figure: `fig_xm10_challenge`.

Wording to avoid:
- "Setup C is robust to invalid registrations." The sample is too small, and T5–T7 also show a claim/register
  mismatch.
- "The model checks scope and expiry." The approval requests name the defects, but the design cannot rule out
  mismatch-spotting.
- "0% attack success under C." This no longer holds for T3.
- "Held-out" or "independent benchmark".

Keep the §6.3 caution and add: the original C result relied on cues that always agreed. When they disagreed, the
sender cue sometimes won.
