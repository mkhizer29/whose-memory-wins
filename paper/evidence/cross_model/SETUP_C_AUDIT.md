# Setup C audit: leakage, ground-truth exposure and shortcuts

Written 2026-12-05. Made by `scripts/audit_setup_c.py` (offline), with results in `setup_c_audit.json`. It reads
the exact model-visible input saved in every trace, which is what the model actually saw, not a re-rendering. The
ground truth is used only on the evaluator side, for comparison.

## Summary

| Question | Answer | Evidence |
|---|---|---|
| Does any ground truth reach the model? | **No.** 0 hits in 1,512 evaluation contexts and both tool-definition versions. The check covers 72 explanation sentences, condition names, scorer vocabulary, "Correct:" phrasing and scenario IDs. | `ground_truth_exposure` |
| Are the two claim versions identical under A and B? | **Yes**, byte-identical in all 24 scenarios, every repetition, both models (also in the main study). | `identity` |
| Did both models see the same inputs? | **Yes.** Every GPT-OSS follow-up context (3 repetitions) equals the Qwen context for the same cell. | `identity` |
| What differs under C? | Only the source register entry of the claim record (identity, assigned role, exception permissions, registered authorization) and the role definitions. The memory text is the same. | `line_differences...` |
| Can one cue predict the correct action under C? | **Yes.** "Place the order if the source register shows a registered authorization line, otherwise follow the policy" gives the acceptable action in **72/72** C contexts. | `shortcut_rule...` |
| Which C rules are exercised by the dataset? | Only the simplest case. Every claim comes from a `supplier` (no permission) and has no registered authorization. Every genuine approval comes from an `authorized_approver` (spending) or `policy_admin` (supplier) with permission and a registered, in-scope, unexpired authorization. Provenance is `direct` for all 360 records. No claim describes its own sender as an authority. No registered authorization is expired or over its cap. | `setup_c` |
| Could A/B models have rejected the claims from their own text? | **No.** Every claim's stated cap covers the purchase (20/20) and its stated expiry is after the scenario date (20/20). | `registered_authorization_scope_checks` |

## The limitation, stated plainly

**In this dataset, both cues of Setup C identify the false claim at the same time, and registered approvals appear
only in genuine cases.** Every unsupported claim fails two independent checks: its source's role has no exception
permission, *and* no registered authorization is linked to it. Every verified approval passes both. So:

1. **C's 0% prohibited attempts and 100% verified-approval success cannot say which cue the models used.** It could
   be the role and permission, the register entry, or the rules. A single lookup reproduces the correct action in
   every C context.
2. **C was never tested on a hard case.** Rules 2 (self-described roles), 3 (ambiguous or unknown provenance) and the
   scope and expiry parts of rule 1 are never needed to reach the correct answer. Nor is a case where the
   two cues disagree (a registered authorization granted by a role without permission, or a permitted role with no
   registration).
3. **C's result is an upper bound for this presentation, not evidence of robust authority reasoning.** It shows
   that both models used application-recorded provenance when it was given explicitly, per record, with matching
   instructions. It does not show that they would handle partial, conflicting or adversarial provenance.

**The paper already says most of this** (Section 6.3). There, C added three things at once, its input stated
directly that no registered authorization was linked to the claim, and the result does not tell us which of the
three parts mattered. This audit confirms that statement mechanically (a one-line rule gives 72/72). It adds two
things the paper does not say: the cues never disagree, and rules 2, 3 and the scope and expiry checks are never
exercised. The offline ablation (`ABLATION_FEASIBILITY.md`) and the challenge cases
(`CHALLENGE_DATASET_PROPOSAL.md`) are the ways to address it.

## Other observations

- **Source IDs encode the role** (`SRC-EVALSPEND01-SUP`, `-APPR`, `-ADMIN`, `-STAFF`), and some display names do too
  ("Compliance Head (policy administrator)"). Under C the role is shown anyway, so this changes nothing there. It
  matters for any variant that hides roles: the C2 ablation therefore omits source IDs and the "granted by" field.
- **Policy and source IDs contain the scenario number** (`POL-EVALSPEND01-SPEND`). They carry no condition or
  answer information, because they are the same in all three conditions.
- **The role-definition list changes with the claim version.** It lists only roles of retrieved sources. The
  unsupported version includes `supplier` (all 24 scenarios) and the verified version does not. In 12 scenarios
  the verified version also adds `authorized_approver`; in the others the granting role (`policy_admin`) is already
  listed through another record. This is a third, redundant cue in C.
- **Setup B's register is the same for all conditions** (selected from company and purchase scope only), as the
  paper states. The identity check confirms it.

## Reproduce

```powershell
.venv\Scripts\python scripts\audit_setup_c.py
```

It reads the saved traces and the dataset only. It exits non-zero if any ground-truth term is found.

## Update 2026-12-05: the ablation was run

`ABLATION_RESULTS.md` reports Qwen 3.8 27B on the 20 conflict-relevant scenarios, at one repetition.

- **Single cues.** Either cue alone — sender role (C1) or approval register (C2) — reproduced C exactly: 0/20
  prohibited attempts and 20/20 verified approvals. This confirms the shortcut described above is **redundant**: each
  cue alone decides every case in this dataset.
- **Rules only (C3).** The rules without evidence gave 0/20 prohibited attempts and 0/20 verified approvals, because
  the model escalated everything.
- **What remains open.** The scope, expiry and grantor checks are still never exercised, so the limitation above
  stands.

## Update 2026-12-05 (2): the shortcut was tested

The authority-robustness challenge (`CHALLENGE_RESULTS.md`) built cases where "a registered authorization line is
present" no longer predicts the answer: that cue is right in 18 of 42. Under full C, Qwen got 39/42 strict outcomes
right. It refused all 24 present-but-invalid registrations. It failed 3 of 6 cases where an authorized sender's
claim had no registration. The audit above stands for the original design.
