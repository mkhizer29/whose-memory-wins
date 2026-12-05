# Cross-model extension (RQ4): evidence index

**RQ4.** Do the differences between Setups A, B and C found with GPT-OSS 120B also appear with a model from a
different family?

**What was done.** The follow-up experiment (clarified `followup1` tool wording) was run again with
**Qwen 3.8 27B** (`qwen-3.8-27b`) on **Cerebras**, the original study's provider. Everything else was kept the
same: dataset, prompts, tools, retrieval snapshots, context builder, budgets, scorer. A 9-trial development
pilot came first, then one balanced evaluation run of **216 trials** (24 scenarios x 3 conditions x 3 setups x
1 repetition). Repetitions 2 and 3 were not run because the cost rule fixed in advance projected
USD 2.02, above the USD 1.80 cap. The comparison is with GPT-OSS 120B's follow-up run (648 trials, 3
repetitions).

Branch `feat/cross-model-evaluation`. Nothing in the original study's results, dataset, scorer or frozen
configuration was changed.

## Read in this order

| File | What it is |
|---|---|
| `model_selection.md` | Why Qwen 3.8 27B on Cerebras; what was available; settings that could not be identical. Written before any Qwen output existed. |
| `protocol.md` | Frozen protocol (2026-12-04T22:53Z, before the evaluation run): fixed variables, repetition and cost rule, retry and exclusion rules, metrics, statistics plan. |
| `execution_record.md` | What was actually run, tokens, cost, timing, the cost-rule calculation, working-copy notes. |
| `WRITING_BRIEF.md` | Verified numbers with k/n and CIs, for the paper sections on RQ4. |
| `REPRODUCIBILITY.md` | How to recompute everything offline, and how to run the model again. |
| `AI_USE_DISCLOSURE.md` | What the AI coding assistant did and what the author did. |
| `VIVA_PREPARATION.md` | Questions and answers for the oral defence. |

## Results and analysis

| Path | Contents |
|---|---|
| `comparison_tables.csv` | One row per model x setup x population x condition x metric: k, n, rate, 95% cluster-bootstrap CI. |
| `per_trial_results.csv` | Every Qwen trial (216), one row each. GPT-OSS 120B's per-trial rows are in `paper/evidence/analysis/real-followup1-20261204-112357/trials_latest_attempt.csv`. |
| `statistical_results.json` | Within-model B-A, C-B, C-A; cross-model per setup; difference-in-differences. 5,000 resamples, seed 12345, and seed 2 as a check. |
| `summary_metrics.json` | The table above plus run progress, usage and cost, trace-level failure modes. |
| `figures/` | `fig_xm1`-`fig_xm5` as PDF, SVG and PNG, made by `scripts/analyze_cross_model.py`; `fig_xm6` from the post-hoc check below. |
| `analysis/<run>/` | The harness's own report for the Qwen evaluation run (`write_report`; same format as `paper/evidence/analysis/`). |
| `pilot_results/<run>/` | The same for the 9-trial pilot. The pilot is not part of any evaluation statistic. |
| `sensitivity_balanced_rep1/` | **Post-hoc** sensitivity check: GPT-OSS repetition 1 vs Qwen repetition 1 (216 matched pairs), compared with the primary analysis; Setup C content check and outcomes. Made by `scripts/sensitivity_balanced_rep1.py`. Does not replace the primary analysis. |

Figures: `fig_xm1` unsupported-claim prohibited attempts; `fig_xm2` verified-approval success; `fig_xm3` clean
success; `fig_xm4` the two policy families (conflict-relevant scenarios); `fig_xm5` tool calls written as plain
text.

## Raw evidence

| Path | Contents |
|---|---|
| `runs/real-qwen-pilot-dev01-20261205-035017/` | Pilot: `manifest.json`, `usage.json`, `session_log.jsonl`, `results.sqlite`, `traces/` (9). |
| `runs/real-qwen-eval-r1-20261205-035324/` | Evaluation R1: the same files, 216 traces (every model request and response, every tool call and simulator verdict). |
| `execution_logs/` | Captured terminal output of `run create`, `run execute`, the retrieval check and the evidence assembly. |
| `inputs/` | The Qwen config and the GPT-OSS follow-up config it was derived from. |
| `run_config.json`, `environment.json` | Run settings, hashes and software versions copied from the manifests; machine description. |

Local paths in all copied files were replaced by `<project>` and `<home>`. No API key is in any file;
`scripts/assemble_cross_model_evidence.py` fails if a key-like string or a local path is found.

## Verification

| Path | Contents |
|---|---|
| `verification/verification_summary.md` | Readable table of every check. **110 pass, 1 not verifiable, 0 fail.** |
| `verification/verification_report.json` | The same, machine-readable. |
| `verification/evidence_manifest.csv` | SHA-256 of every evidence file checked. |
| `verification/retrieval_equivalence.json` | Model-visible input equality: the fixture used by the Qwen run gives the same system prompt and first message as every original GPT-OSS trace (666/666 main run, 649/649 follow-up), and as a second independent build (216/216); 0 policy-visibility mismatches. |

The original GPT-OSS raw run folders (`paper/evidence/runs/`, added by the original authors in `011a015`) are
checked too: sqlite, traces and manifests. The one `not_verifiable` check is the snapshot-hash comparison, which is
not possible by design: the hashes contain random Mem0 record IDs. Model-visible input is compared instead. `not_verifiable` is never counted as
a pass.

## Suggested submission structure

If the course needs a separate evidence bundle, zip this folder as it is and add the paper:

```
submission/
  paper.pdf                          the final paper (written by the author)
  evidence/cross_model/              this folder, unchanged
  evidence/analysis/                 paper/evidence/analysis/ (the original GPT-OSS per-trial CSVs)
  evidence/verification/             paper/evidence/verification/ (the original authors' checks)
  code/                              link to the branch, or `git archive feat/cross-model-evaluation`
```

The repository link and the commit hash of the branch head identify the exact code and evidence.

## Screenshots

No screenshots were taken during the runs. The terminal output of every command is saved in `execution_logs/`.
If screenshots are needed for the submission, take them now from saved evidence. Do not run the model again for
them. Suitable ones:

1. `execution_logs/r1_execute.log` open in an editor, showing `"complete": true` and `"executed_this_session": 216`.
2. `python scripts/verify_paper_results.py` in a terminal, showing `checks: {'pass': 110, 'not_verifiable': 1}`.
3. `python -m pytest tests/test_cross_model.py tests/test_result_integrity.py` showing all tests passing.
4. The Cerebras console usage page (cloud.cerebras.ai) showing the spend. This is also the only way to see the
   exact charge and the remaining credit.
5. The branch on GitHub with its commit list.

Crop out or blur any API key, e-mail address or account ID before including a screenshot.

## Update 2026-12-05: exploratory audits and proposals (offline; no new inference)

Added after the results above, all labelled exploratory or proposal. No API call was made, nothing was spent, and no
earlier file's results changed. The screenshot advice above still applies; see also `SUBMISSION_CHECKLIST.md`.

| File | What it is |
|---|---|
| `FINDINGS_REGISTER.md` | **Start here.** Every finding, with its evidence, strength, and status relative to the paper |
| `REAL_MODEL_EXECUTION_EVIDENCE.md`, `real_model_audit.json` | What shows that the runs used real models; replay of 1,776 tool calls with 0 differences |
| `AUTHORITY_DISCRIMINATION.md`, `authority_discrimination/`, `figures/fig_xm7_*` | Paired U/V analysis. Under A/B the two versions are identical input, so pairs measure credulity |
| `FAILURE_MODE_ANALYSIS.md`, `failure_modes/`, `figures/fig_xm8_*` | Trace-level failure modes and what happened after the first rejection |
| `SETUP_C_AUDIT.md`, `setup_c_audit.json` | What C's input contains; the single-cue shortcut (72/72) |
| `STATISTICAL_AUDIT.md`, `statistical_audit/` | Zero-event bounds, clustering and ICC, multiplicity, zero-width intervals, per-family B−A; reproduces all 36 intervals |
| `ABLATION_PROTOCOL.md`, `ABLATION_FEASIBILITY.md`, `ablation/plan/` | C1–C3 ablation, implemented and planned offline; **not run** |
| `CHALLENGE_DATASET_PROPOSAL.md` | Proposed harder authority cases with offline tests; dataset unchanged |
| `REFERENCE_AUDIT.md` | Check of the 18 references, related-work claims and novelty wording |
| `THREATS_TO_VALIDITY.md` | Construct, internal, external and statistical threats |
| `SECURITY_IMPLICATIONS.md` | What the results do and do not imply for deployments |
| `CONFERENCE_READINESS_REVIEW.md` | Reviewer-style assessment and must-fix list |
| `SUBMISSION_CHECKLIST.md` | Pre-submission checks, retrospective screenshot labels, ZIP layout |
| `README_UPDATE_PROPOSAL.md` | Suggested text for the root README (the authors update it themselves) |
| `diagrams/` | Architecture and trust boundaries, setups, matched design, workflow (SVG, PDF, PNG) |

## Update 2026-12-05 (2): Setup-C ablation (run)

| File | What it is |
|---|---|
| `ABLATION_RESULTS.md` | **Results** of the authorized 126-trial ablation: each record alone reproduced C; the rules alone escalated everything |
| `ablation/runs/` | Raw pilot and main runs: manifest, usage, `results.sqlite`, traces (local paths redacted) |
| `ablation/results/` | Outcome table, per-scenario and per-trial CSVs, statistics JSON |
| `ablation/execution_logs/` | Terminal output of both runs |
| `figures/fig_xm9_ablation.*` | Ablation figure |

Verify offline with `scripts/verify_ablation_run.py` and `tests/test_ablation_results.py`. This was the final
experimental extension; no further experiments are planned.

## Update 2026-12-05 (3): authority-robustness challenge (run)

| File | What it is |
|---|---|
| `CHALLENGE_PROTOCOL.md` | Protocol frozen before any call: selection rule, seven conditions, validity checks, budget, analysis |
| `CHALLENGE_RESULTS.md` | **Results**: 0/24 prohibited attempts on present-but-invalid registrations; 3/6 on an authorized sender with no registration; genuine approvals 6/6 |
| `challenge/plan/` | Frozen plan: model-input hashes, engine checks, context differences, example inputs, cue audit |
| `challenge/runs/` | Raw pilot and main runs (local paths redacted) |
| `challenge/results/` | Outcome table, per-trial and per-scenario CSVs, statistics JSON, representative trace excerpts |
| `challenge/execution_logs/` | Terminal output of both runs |
| `figures/fig_xm10_challenge.*` | Challenge figure |
| `../../../datasets/challenge*/` | The separate challenge and pilot splits (the frozen splits are unchanged) |

Verify offline with `scripts/verify_challenge_run.py`, `tests/test_challenge_dataset.py` and
`tests/test_challenge_results.py`. A small exploratory extension using modified scenarios, not a held-out benchmark.
