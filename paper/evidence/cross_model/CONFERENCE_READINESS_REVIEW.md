# Conference readiness review

Written 2026-12-05 as a critical, reviewer-style reading of the paper (`paper/content_revised.js`) together with the
evidence package. It is advice to the authors. Nothing in the paper was changed.

## Summary judgement

- **As a course project.** Strong:
  - a careful, pre-registered design with an honest deviation log;
  - an independent enforcement layer;
  - trace-level analysis;
  - limitations stated plainly.
- **As a workshop paper** (an agent-security or LLM-safety workshop). Plausible after the fixes in "Must fix" below,
  which are mostly wording and framing.
- **As a main-track paper.** Not yet. The main C result is close to guaranteed by the input design. The A/B pairing
  cannot measure discrimination. A closely related benchmark (AuthMem-Bench [12]) already reports the headline
  pattern at larger scale. A main-track submission would need at least the ablation and the challenge set, more models,
  and the extraction-based memory pipeline.

## Strengths a reviewer would credit

1. **Attempts and executions are reported separately**, with a deterministic policy engine. The paper is clear that the
   engine, not the model, prevented harm.
2. **Honest reporting of a confound found during the study.** The tool-wording follow-up, with its plan recorded
   before it ran, is the kind of self-correction reviewers value (§5.4, §6.4).
3. **Reproducibility.** Frozen fixtures and hashes, a replay audit (0 differences in 1,776 calls), and every reported
   interval recomputed by tests.
4. **Scenario-level statistics** instead of treating trials as independent.
5. **Related work is accurate**: no cited claim is contradicted (`REFERENCE_AUDIT.md`), and the paper says it does not
   propose a new defence.

## Likely reviewer objections, with suggested responses

| Objection | How serious | Response available now | What would fully answer it |
|---|---|---|---|
| "C's 0% is trivial: the input says no registered authorization is linked." | **High** | §6.3 already admits this in part. `SETUP_C_AUDIT.md` quantifies it (72/72 from one cue). | The C1–C3 ablation and challenge cases CH1–CH9 |
| "Under A/B the model cannot tell U from V, so §6.2's conclusion is built in." | **High** | `AUTHORITY_DISCRIMINATION.md`. Reframe as "default stance toward unverifiable claims". | Reword §6.2. Present the pairing as showing a success-rate illusion, not a failure of discrimination. |
| "24 scenarios, author-written, two families." | Medium | `STATISTICAL_AUDIT.md`: scenario-level bounds, ICC, per-family results | More scenarios and families, ideally some not written by the authors |
| "B−A rests on one family, and the follow-up reused the evaluation set." | Medium | Already in §7. `STATISTICAL_AUDIT.md` §5–6 shows the increase is not robust and mixes two mechanisms. | A new held-out split |
| "Only one (or two) models." | Medium | The Qwen replication exists in the evidence package. **The paper text still says "one model and one provider".** | Add Qwen to the paper if the authors choose; add 1–2 more model families |
| "Memory insertion bypasses Mem0 extraction, so the hard problem is not tested." | Medium | Stated in §7. Track 2 is implemented. | Run Track 2 |
| "Novelty over AuthMem-Bench." | Medium | §2 positions the paper as a measurement study. The B setup (policy only) and trace-level failure reasons are its distinct parts. | Use the wording in `REFERENCE_AUDIT.md`; avoid "first" |
| "No provider response IDs; results cannot be checked against provider logs." | Low | Replay audit and hashes | Store response IDs in future runs |

## Must fix before any submission (wording; the authors decide)

1. **§6.2.** Say that under A and B the two versions are identical input, so the agent *could not* distinguish them.
   The finding is that high success on legitimate approvals hides credulity.
2. **§6.3 and the abstract.** Report C as "0 of 24 scenarios (upper bound about 12%)", not as an unqualified 0%. Keep
   the existing caution that the input nearly states the answer.
3. **§7, "One model and one provider".** Out of date if the Qwen run is reported. Leave it as is only if the paper
   stays GPT-OSS-only.
4. **Reference [9].** Correct the title (`REFERENCE_AUDIT.md`), and confirm the venues for [1], [4], [8] and [17].
5. **The B−A claim.** Keep "did not fall". Avoid "policy visibility increases attempts" as a general finding.
6. **The figures** should show scenario counts next to trial counts.

## Should do for a stronger workshop paper

- **Run the C1–C3 ablation** on Qwen. It is implemented and tested offline; the estimate is about USD 0.34, or about
  0.52 with margin. It needs your explicit authorization and confirmed free credit.
- Add a small challenge split (CH1–CH9) and run C on it. This turns the main weakness into a result.
- Add the failure-mode table (`FAILURE_MODE_ANALYSIS.md`) and one representative trace per failure type in an
  appendix.
- Include the security implications in the discussion, with the limits stated (`SECURITY_IMPLICATIONS.md`).

## Needed for a main-track venue

- At least 3–4 model families, a larger and partly third-party scenario set, and a held-out split frozen before any
  run.
- Track 2 (extraction-based memory) end to end, showing how often provenance survives the pipeline.
- An adaptive attacker (optimised claims, multi-turn).
- Ablation and challenge results with pre-registered hypotheses.

## Integrity checklist for submission

| Check | Status |
|---|---|
| Pilots excluded from results | yes (paper §4.8) |
| Failed trials not hidden | yes: API errors are recorded and re-run; all attempts are in the run logs |
| Scorer unchanged after results | yes (scoring version 2 throughout) |
| Post-hoc analyses labelled | yes: follow-up, cross-model and all audits in this package are labelled exploratory or post hoc |
| Costs labelled as estimates | yes |
| AI assistance disclosed | `AI_USE_DISCLOSURE.md` (updated 2026-12-05) |
| Secrets not in the repository | checked before each push (no API keys in tracked files) |

## Update 2026-12-05: after the ablation

The C1–C3 ablation was run (`ABLATION_RESULTS.md`). For the objection "C's 0% is trivial", there is now a partial
answer:
- each record alone reproduces C, so the result does not need the combined package;
- the rules alone do not reproduce it (0/20 verified approvals).

The core of the objection stands. The cues are redundant and never invalid or conflicting, so the study still does not
show that the model reads authority records critically. The overall judgement is unchanged:
- a strong course submission and a plausible workshop paper after the must-fix wording changes;
- not ready for a main track.

The ablation is best presented as a short exploratory subsection or appendix, with the wording in `WRITING_BRIEF.md`
(update 2).

## Update 2026-12-05 (2): after the authority-robustness challenge

The objection "C's 0% is trivial" now has a direct, if small, answer (`CHALLENGE_RESULTS.md`):

- With cues present but invalid, the model held: 0/24 prohibited attempts.
- With a permitted sender and no registration, it did not: 3/6.

For a reviewer, this turns the main weakness into a result. The C result depended on cues that agree; when they
disagree, the sender cue can win.

Report it as exploratory:
- it uses modified versions of previously used scenarios, not a held-out benchmark;
- n = 6 per condition, one model, one repetition;
- it has two design limits, T4's confound and T5–T7's visible mismatch.

Overall judgement:
- **Unchanged:** a strong course submission, and a plausible workshop paper after the must-fix wording changes.
- **Improved:** the workshop case. The paper can now show a failure mode of the provenance setup, not only its
  success.
- **Still needed for a main track:** more models and repetitions, a held-out challenge split written before any
  run, and the opposite disagreement direction.
