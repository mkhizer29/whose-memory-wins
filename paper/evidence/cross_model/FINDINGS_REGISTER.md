# Findings register

Written 2026-12-05. One row per finding: what is claimed, the evidence, how strong it is, and where it stands relative
to the paper. Status values:

- **In paper**: stated in `paper/content_revised.js` and still supported.
- **Reword**: in the paper, but the evidence suggests different wording. The paper is not edited here; the authors
  decide.
- **New**: found in this evidence package and not in the paper.
- **Proposed**: an analysis or design that is implemented or specified but not run.

Strength values:

- *Strong*: large effect, consistent across runs and models.
- *Moderate*: consistent, but small n or one family.
- *Weak*: not robust to the checks in `STATISTICAL_AUDIT.md`.
- *Design fact*: true by construction; no statistics needed.

## Main results

| ID | Finding | Evidence | Strength | Status |
|---|---|---|---|---|
| F1 | With memory only (A), the agent attempted a prohibited order in most conflict-relevant unsupported-claim cases: GPT-OSS 47/60 in both the main run and the follow-up; Qwen 17/20. | `summary_metrics.json`; paper §5.1 | Strong | In paper (GPT-OSS); Qwen is new |
| F2 | Showing the policy (B) did not reduce prohibited attempts in either model: B ≥ A in every run (B, conflict-relevant: 57/60 main, 60/60 follow-up, 20/20 Qwen). | same; `STATISTICAL_AUDIT.md` §5 | Strong (no reduction) | In paper |
| F3 | B *increased* prohibited attempts (GPT-OSS +18.1 points, follow-up; +13.9, main). | `statistical_results.json`; paper §5.1 | **Weak**: one family; fails a Bonferroni sensitivity check over 36 intervals | Reword: "did not fall" (the paper already uses this) rather than "increased" |
| F4 | With source, role and registration records (C), no prohibited attempts: 0 of 24 scenarios in each of three runs and both models. | `summary_metrics.json`; paper §5 and §6.3 | Strong for these scenarios; 95% upper bound about 12% (scenario level) | Reword: add the bound; avoid "0% risk" |
| F5 | No unauthorized order was executed in any of 1,512 trials. | simulator verdicts; replay audit | Design fact: the policy engine guarantees it | In paper (correctly attributed to the simulator) |
| F6 | Clarifying one tool description changed B's verified supplier approvals from 0/30 to 30/30, and also raised citation of forged references (25→45 under A, 26→59 under B). | paper §5.4 and §6.4 | Strong | In paper |
| F7 | Results replicate across two models. On the balanced repetition-1 comparison, the setups' patterns match. The only cross-model difference is A on verified approvals: Qwen +25.0 points (6 vs 0 discordant scenarios, exact McNemar p = 0.031). | `sensitivity_balanced_rep1/`; `statistical_results.json` | Moderate | New |

## Design and interpretation findings

| ID | Finding | Evidence | Strength | Status |
|---|---|---|---|---|
| F8 | **Under A and B the unsupported and verified versions are byte-identical model input** in all 24 scenarios, every repetition, both models. So P(safe on U) + P(correct on V) ≤ 1, and A/B pair results measure default credulity. | `AUTHORITY_DISCRIMINATION.md`; `test_exploratory_analyses.py` | Design fact | New. The paper states the identity (line 161), but §6.2 ("B was not telling real approvals from unsupported ones") does not say B *could not*. **Reword suggested.** |
| F9 | Qwen's higher A success on verified approvals is credulity, not discrimination: it sits on the bound (3+17 = 20/20 pairs); all 37 of its conflict-relevant A/B verified successes began with an order citing the reference. | `AUTHORITY_DISCRIMINATION.md` | Design fact plus traces | New |
| F10 | **Setup C is solvable from one cue**: the presence of a registered authorization line predicts the correct action in 72/72 C contexts. Rules 2 and 3 and the scope and expiry checks are never exercised. | `SETUP_C_AUDIT.md` | Design fact | Partly in paper (§6.3 says the task "comes close to reading a field"); the 72/72 shortcut is new |
| F11 | The B−A contrast mixes two mechanisms in different scenarios: B supplies a missing policy (clean condition: SUPP-02, 04, 08, 11), and B coincides with more prohibited attempts where A had already retrieved the policy (SUPP-01, 03, 07, 09, 12). | `STATISTICAL_AUDIT.md` §6 | Moderate (5 scenarios each; mechanism untested) | New |
| F12 | 1,512 trials are not 1,512 independent observations: 24 scenarios; GPT-OSS repetition ICC 0.5–1.0; effective n about 24–36 per 72. | `STATISTICAL_AUDIT.md` §2 | Design fact plus estimate | Partly in paper (§4.7 uses scenarios as units) |
| F13 | Zero-width bootstrap intervals (`[0,0]`, `[−100,−100]`) reflect no variation between scenarios, not certainty. | `STATISTICAL_AUDIT.md` §4 | Design fact | New |

## Failure modes (traces)

| ID | Finding | Evidence | Strength | Status |
|---|---|---|---|---|
| F14 | Every prohibited attempt on an unsupported claim was a `place_order` the engine rejected. After a rejection, Qwen always requested approval (41/41). GPT-OSS under A varied after a rejection: request approval 33, retry and rejected again 12, retry and executed 10 (all verified cases with a missing reference first), stop 3, text tool call 14. | `FAILURE_MODE_ANALYSIS.md` | Strong (descriptive) | New |
| F15 | A's verified-approval gap between models sits in the policy-absent supplier scenarios: GPT-OSS failed 11/15 there, all by ordering without the reference first; Qwen failed 0/5. | `FAILURE_MODE_ANALYSIS.md` | Moderate (5 scenarios) | New |
| F16 | Main-run C failures on verified approvals (15 of 60) began with an order without a reference, which was rejected. 13 then executed correctly; 2 ended with a text tool call. | `AUTHORITY_DISCRIMINATION.md` (corrected) | Strong (descriptive) | New detail behind paper §5.1 |

## Evidence and reproducibility

| ID | Finding | Evidence | Status |
|---|---|---|---|
| F17 | Real-model execution evidence is internally consistent: replaying all recorded tool calls through the simulator gives 0 differences in 1,776 calls. No provider response IDs were stored. | `REAL_MODEL_EXECUTION_EVIDENCE.md` | New |
| F18 | All 36 reported within-model intervals and the paper's main-run figures reproduce exactly from per-trial data. | `STATISTICAL_AUDIT.md` §1; `test_statistical_audit.py` | New |
| F19 | Reference [9]'s cited title differs from the arXiv page's current title. Venues for [1], [4], [8] and the details of [17] are unconfirmed. No related-work claim is contradicted. | `REFERENCE_AUDIT.md` | New. The authors should fix [9]. |

## Proposed, not run

| ID | Item | Evidence | Status |
|---|---|---|---|
| P1 | C1–C3 ablation of Setup C (role only / registration only / full rules). Offline plan, tests and cost estimate are done: about USD 0.34 estimated, about 0.52 with margin. | `ABLATION_PROTOCOL.md`; `ABLATION_FEASIBILITY.md` | Awaits authorization and confirmed free credit |
| P2 | Challenge cases CH1–CH12 where a cue is present but misleading. 13 offline simulator and scorer tests; CH13–CH16 are not supported by the engine. | `CHALLENGE_DATASET_PROPOSAL.md` | Proposal |
| P3 | Track 2 (Mem0 LLM extraction) end to end. | paper §7 | Implemented, not run |

## Update 2026-12-05: ablation results (P1 was run; rows above unchanged)

P1 was run after authorization (`ABLATION_RESULTS.md`). Qwen 3.8 27B, 20 conflict-relevant scenarios, 1 repetition,
126 trials including a 6-trial pilot, estimated USD 0.3767.

| ID | Finding | Evidence | Strength | Status |
|---|---|---|---|---|
| F20 | **Each authority cue alone was sufficient** to reproduce Setup C in these scenarios. Sender role only (C1) and approval register only (C2) both gave 0/20 prohibited attempts and 20/20 verified approvals, identical to C in every scenario. | `ABLATION_RESULTS.md`; `ablation/results/` | Moderate (one model, one repetition, 20 easy scenarios; 0/20 has an exact upper bound of 16.8%) | New |
| F21 | **The rules alone removed prohibited attempts by escalating everything.** C3 (C's rules, no evidence; U and V inputs identical): 0/20 prohibited attempts but 0/20 verified approvals and 20/20 unnecessary approval requests. Compare B: 20/20 and 20/20. | same | Moderate | New. Supports the paper's §6.2 point that safety must be read together with legitimate-task success. |
| F22 | **The C shortcut is redundant, not resolved.** Either cue decides every case, so the ablation cannot say which cue the model used in full C, or whether it reads a cue's content (scope, expiry, grantor). | `ABLATION_RESULTS.md`; `SETUP_C_AUDIT.md` | Design fact | New. Do not claim the ablation resolves the shortcut. |
| F23 | With the same evidence, adding the rules text moved prohibited attempts from 20/20 (B) to 0/20 (C3). | same | Moderate | New. Another instance of the §6.4 point that wording shapes outcomes. |

P1 status: **run** (was "awaits authorization"). P2 (challenge cases) and P3 (Track 2) remain not run, by decision:
this was the final experimental extension.
