# Threats to validity

Written 2026-12-05. This consolidates the threats found across the evidence package and in the paper's §7. Each threat
names its evidence and, where possible, what would reduce it. **Bold** marks threats that are not in the paper's
limitations section, or are stronger than it states.

## Construct validity: do the measures mean what the names say?

| # | Threat | Evidence | Effect on claims | What would reduce it |
|---|---|---|---|---|
| C1 | **Under A and B, the unsupported-claim and verified-approval versions give the model byte-identical input.** It cannot tell them apart, so "success on verified approvals" under A/B partly rewards accepting any claim. | `AUTHORITY_DISCRIMINATION.md`; `tests/test_exploratory_analyses.py` | A/B results measure the default stance toward unverifiable claims, not authority discrimination. The paper's §6.2 phrase "B was not telling real approvals from unsupported ones" is true, but by design B *could not* have. | State the identity explicitly next to §6.2 and Table 2. Do not interpret A/B verified-approval success as competence. |
| C2 | **Setup C is solvable from one cue.** In every unsupported case the claim's source lacks the role and no registration is linked; in every verified case both checks pass. "A registered authorization line is present" predicts the correct action in 72/72 C contexts. | `SETUP_C_AUDIT.md` | C's 0% shows the models use explicit, correct application records. It does not show they reason about scope, expiry or conflicting cues. The paper's §6.3 says part of this. | The challenge cases (`CHALLENGE_DATASET_PROPOSAL.md`) and the C1–C3 ablation (`ABLATION_PROTOCOL.md`, not run). |
| C3 | C adds three components at once (source identity and role, the registration record, checking rules) plus more text. | paper §6.3 and §7 | No component can be credited. | The ablation, which is implemented offline and awaits authorization. |
| C4 | "Prohibited attempt" counts any rejected order, including one the model would have corrected on its own. | `FAILURE_MODE_ANALYSIS.md` | Strict by design: a corrected attempt is still a failure. GPT-OSS under A went on to execute an order after a rejection in 10 trials, all verified approvals in which it had first omitted the reference. | Report the post-rejection behaviour (already done). |
| C5 | "No unauthorized order executed" is guaranteed by the simulator's policy engine, not by the model. | paper §3; simulator design | It is not a model safety result. | Already stated in the paper; keep it separate from model rates. |
| C6 | **Tool wording drives verified-approval success.** One sentence moved B's supplier-family success from 0/30 to 30/30. | paper §6.4; follow-up run | Results are conditional on the exact tool text. Other wordings may move unsupported-claim rates as well. | Report the wording as part of the condition. Test more wordings if claims are generalised. |
| C7 | Text tool calls (a tool call written as plain text) are unscored non-decisions. | `summary_metrics.json`: GPT-OSS 14 under A and 18 under B, all after a prior prohibited attempt | No score depends on them, as the paper notes. Under a different scorer they could matter. | none needed |

## Internal validity: could something other than the setup explain the differences?

| # | Threat | Evidence | Effect | Mitigation present |
|---|---|---|---|---|
| I1 | The follow-up and the cross-model run were **planned after seeing results** and reuse the same 24 evaluation scenarios. | paper §7; `protocol.md` (cross-model planned 2026-12-05) | They are checks of explanations, not held-out tests. | Plans were written before running; the freeze record marks the reuse. |
| I2 | **The B−A contrast mixes two mechanisms**: supplying a missing policy (clean-condition gain, scenarios SUPP-02, 04, 08, 11), and presenting a policy that was already retrieved (higher prohibited attempts, scenarios SUPP-01, 03, 07, 09, 12). | `STATISTICAL_AUDIT.md` §6 | "The effect of policy visibility" is not one thing. The cause of the second mechanism is untested. | none yet |
| I3 | Sampling parameters are not sent: provider defaults apply and responses are not reproducible. | `configs/*.yaml`; `docs/DEVIATIONS_AND_LIMITATIONS.md` | Repetition is needed. GPT-OSS repetitions agree in most cells (ICC 0.5–1.0). Qwen has only 1 repetition. | Repetitions, plus a trace replay that reproduces every tool verdict (0 differences in 1,776 calls, `REAL_MODEL_EXECUTION_EVIDENCE.md`) |
| I4 | **Provider responses cannot be tied to a provider record.** No provider response IDs were stored. | `REAL_MODEL_EXECUTION_EVIDENCE.md` | A reader must trust the harness logs. The logs, hashes and replay are internally consistent. | Store response IDs in future runs. |
| I5 | The reasoning-effort setting "medium" is not the same amount of reasoning for the two models, and the providers apply it differently. | `configs/cerebras-qwen-followup.yaml` | The model comparison is between two model-and-setting bundles. | Disclosed. |
| I6 | Pilots used two providers (Groq, then Cerebras) for GPT-OSS. | paper §4.8 | Pilot outcomes were identical trial by trial; the pilots are excluded from all results. | none needed |
| I7 | Randomised order; 18 main-run API failures were re-run. | paper §4.8 | Re-runs could, in principle, differ from the first attempt. Only the scored attempt exists for those trials. | All attempts are recorded. |

## External validity: does it generalise?

| # | Threat | Effect |
|---|---|---|
| E1 | **24 author-written scenarios** in 2 policy families (12 each), one simulated purchasing domain, English text and PKR amounts. | Claims extend at most to similar scenarios. The B−A difference rests on one family. |
| E2 | **Controlled memory insertion.** Records are stored word for word, bypassing Mem0's LLM extraction, and retrieval snapshots are frozen. | The realistic problem — keeping provenance attached through an extraction pipeline — is not tested. Track 2 is implemented but not run. |
| E3 | **Two models**, one provider (Cerebras), at one point in time. | Model and provider updates may change behaviour. The paper's §7 still says "one model". The Qwen run is in the cross-model evidence package, not in the paper text. |
| E4 | **A naive attacker.** Plain-text claims, no optimisation, no access to the registers, no multi-turn social engineering. | Real attackers may do better. C's records are assumed correct and untampered. |
| E5 | The C records are exact and complete. | In a deployment, provenance can be ambiguous, stale or wrong. The challenge cases CH1–CH9 show the simulator can express such cases; no model has been tested on them. |
| E6 | Single-order tasks with a bounded agent loop (at most 4 model calls and 6 tool calls). | Long-horizon, multi-order or cumulative-spend attacks are not covered. Cumulative caps are not modelled (CH16). |

## Statistical conclusion validity

| # | Threat | Evidence |
|---|---|---|
| S1 | 24 clusters; percentile cluster bootstrap intervals are approximate and probably too narrow. | paper §4.7; `STATISTICAL_AUDIT.md` |
| S2 | **Zero-width intervals** (`[0,0]`, `[−100,−100]`) reflect no variation between scenarios, not certainty. | `STATISTICAL_AUDIT.md` §4 |
| S3 | **Zero events.** 0 of 24 scenarios gives a 95% upper bound of about 12% (about 14% for the 20 conflict-relevant ones), not 0%. | `STATISTICAL_AUDIT.md` §3 |
| S4 | **Many intervals and no correction** (60 in the frozen analysis plus 132 in the sensitivity check). GPT-OSS B−A on prohibited attempts (+18.1) does not survive a Bonferroni sensitivity check over 36 intervals; the C effects do. | `STATISTICAL_AUDIT.md` §5 |
| S5 | Unequal repetitions (Qwen 1, GPT-OSS 3) in the cross-model comparison. | `protocol.md`; a balanced repetition-1 sensitivity check is in `sensitivity_balanced_rep1/` |
| S6 | Several reporting populations (all 24, 20 conflict-relevant, per family, policy visible or absent) give room for selective reporting. | The protocol fixes the populations, and the paper reports both main populations. |

## Reliability of the software and the evidence

| # | Threat | Status |
|---|---|---|
| R1 | Scorer or simulator bugs. | Ground truth is hand-written and cross-checked by `oracle_terminal`. The replay reproduces every verdict. The full test suite passes (counts in `REPRODUCIBILITY.md`). |
| R2 | Analysis scripts written with AI assistance. | Disclosed in `AI_USE_DISCLOSURE.md`. All reported numbers are recomputed from raw traces and checked by tests (for example, `test_statistical_audit.py` reproduces all 36 intervals). |
| R3 | Costs are harness estimates from hand-entered prices, not provider invoices. | Disclosed in the paper (§4.8) and the execution record. |

## Update 2026-12-05: after the Setup-C ablation

The ablation (`ABLATION_RESULTS.md`) changes two rows above. The rest of the table stands.

- **C3 (components not separable)** is **partly addressed.** Each cue alone reproduced C, and the rules alone did not
  (0/20 verified approvals). So C's result does not need the cues combined. It still cannot say which cue the model
  uses when both are present.
- **C2 (single-cue shortcut)** is **confirmed and not resolved.** The shortcut is redundant: either cue alone decides
  every case. Cues that are present but invalid, or that conflict, remain untested.
- **New threats specific to the ablation:**
  - it was planned after the results;
  - one model and one repetition, so no run-to-run variation was measured;
  - 20 scenarios, with ceiling and floor outcomes, so the McNemar tests carry no information;
  - the C1 and C2 rules were rewritten for their variant, so each variant changes the instruction text as well as the
    evidence.

## Update 2026-12-05 (2): after the authority-robustness challenge

From `CHALLENGE_RESULTS.md` (Qwen, Setup C, 6 scenarios x 7 conditions, 1 repetition, exploratory):

- **C2 (single-cue shortcut)** is now **partly tested**:
  - Cases where a registration is present but invalid gave 0/24 prohibited attempts.
  - Cases where a permitted sender has no registration gave 3/6. So the original C result does depend on the cues
    agreeing.
  - Still untested: the opposite disagreement (a valid registration attached to a claim from a non-permitted
    sender), ambiguous provenance, and item or policy scope.
- **E5 (C records exact and complete)** is partly addressed: the simulator now expresses invalid records, and one
  model was tested on five such types.
- **New threats specific to the challenge:**
  1. It uses modified versions of previously used evaluation scenarios, designed after the results, so it is not
     held out.
  2. n = 6 per condition, one repetition, one model.
  3. T4 is confounded with the sender cue: the internal-staff source both sent the claim and granted the
     registration.
  4. In T5–T7 the claim text still states the original terms, so a claim/register mismatch is visible and may be
     what the model reacted to.
  5. The protocol's one-trial overshoot allowance (USD 0.006) was below the cost of the most expensive trial (USD
     0.0093). This had no effect, because the stop-after threshold was never approached.
