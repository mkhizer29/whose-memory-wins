# AI-use disclosure: cross-model extension (RQ4)

The cross-model extension on the branch `feat/cross-model-evaluation` was carried out by Aiman Gul Sabir with
the help of an AI coding assistant: **Claude Code** (Anthropic), model **Claude Opus 5.5**, running on the
author's Windows laptop, 4-5 December 2026.

The commits on this branch are authored under the author's GitHub identity, at her request, and do not carry an
AI co-author line. This document is the record of the assistant's part, so that it is not hidden.

## What the author decided

- The research question (RQ4) and the scope of the extension.
- The spending limits: use only the existing Cerebras free-trial credit, a hard cap of USD 1.80 (PKR 500), no
  billing changes or credit purchases. Also the priorities: one balanced 216-trial run first, then repetitions 2
  and 3 only under a rule fixed in advance.
- Authorizing the development pilot and the evaluation run with the chosen model.
- The constraints: original results, dataset, scorer and frozen configuration not to be changed; no fabricated
  results; failed trials not to be hidden; teammates' work not to be overwritten.
- The writing of the paper. The assistant did not edit the paper text (`paper/content_revised.js` and the paper
  documents are unchanged on this branch).

## What the assistant did, under the author's instructions

- Read the repository and checked the base commit and branch.
- Checked which models the author's API keys could reach (provider model lists and documentation) and wrote
  `model_selection.md`.
- Wrote the code changes: optional `reasoning_format` in the OpenAI-compatible provider, config validation, and
  `--rep-start` for `run create`. Also the Qwen config (`configs/cerebras-qwen-followup.yaml`) and the offline
  tests (`tests/test_cross_model.py`, `tests/test_result_integrity.py`).
- Wrote `protocol.md` and froze it before the evaluation run.
- Ran the fixtures, the retrieval-equivalence check, the 9-trial pilot and the 216-trial evaluation run with the
  project's own harness and scorer, which were not changed. It applied the cost rule after R1 and did not run
  repetitions 2 and 3.
- Wrote the evidence, analysis and verification scripts (`scripts/assemble_cross_model_evidence.py`,
  `scripts/analyze_cross_model.py`, `scripts/verify_paper_results.py`, `scripts/check_retrieval_equivalence.py`),
  ran them, and produced the tables, statistics and figures in this folder.
- Drafted this folder's documents: `README.md`, `execution_record.md`, `REPRODUCIBILITY.md`, `WRITING_BRIEF.md`,
  `VIVA_PREPARATION.md` and this file.
- Made the commits and pushed the branch under the author's identity, as she asked.

## What the assistant did not do

- It did not write or change the paper text, and the brief is not paper text.
- It did not change the scorer, the dataset, the prompts, the original runs' results or the frozen configuration.
- It did not choose which results to report. Every trial is reported, none was excluded or re-run, and the
  repetition decision used cost only.
- It did not enable billing, buy credit or use any paid service beyond the free-trial credit (estimated
  USD 0.61 used).

## Checks on the assistant's work

- Every reported number is recomputed by `scripts/verify_paper_results.py`. This script does not import the
  harness's analysis code. 110 checks pass, 0 fail, and 1 cannot be compared by design (snapshot hashes contain random IDs).
- `tests/test_result_integrity.py` deliberately damages copies of the evidence (duplicate trial, missing trial,
  changed result, and so on) to show that the verifier catches each problem.
- The full test suite passes (see `execution_record.md` and the final report).
- The author should still read the code changes, the protocol and the brief before relying on them, and should be
  able to explain them (see `VIVA_PREPARATION.md`).

## Suggested sentence for the paper's AI-use statement

> The cross-model extension (RQ4) was carried out with the help of an AI coding assistant (Claude Code, Anthropic),
> which wrote code, tests and analysis scripts, ran the experiments under a pre-registered protocol and spending
> cap set by the author, and drafted documentation. The author chose the research question and constraints,
> checked the results with an independent verification script, and wrote the paper.

(Adjust it to the course's disclosure rules and to what the original authors already state in Section 8.)

## Update 2026-12-05 (second session; the record above is unchanged)

In a further session on 5 December 2026 the same assistant (Claude Code, Claude Opus 5.5) worked on the same branch,
under the author's instructions. It used **no model API calls and no spending**: USD 0, and no provider limits were
reached.

What the assistant did:

- **Real-model evidence audit.** It wrote and ran `scripts/audit_real_model_runs.py`, which replays the recorded tool
  calls through the simulator, and `REAL_MODEL_EXECUTION_EVIDENCE.md`.
- **Exploratory analyses.** It wrote, ran and tested the analysis scripts:
  - `scripts/authority_discrimination.py`;
  - `scripts/failure_mode_analysis.py`;
  - `scripts/audit_setup_c.py`;
  - `scripts/statistical_audit.py`.

  It also drafted the matching documents: `AUTHORITY_DISCRIMINATION.md`, `FAILURE_MODE_ANALYSIS.md`,
  `SETUP_C_AUDIT.md` and `STATISTICAL_AUDIT.md`. These include the interpretation that A/B pair results measure
  credulity because the inputs are identical. That interpretation was derived by the assistant and checked against
  the traces by tests. The author should judge it before using it.
- **Ablation, not run.** It implemented the C1–C3 ablation code (`src/whose_memory_wins/agent/ablation.py`,
  `scripts/run_ablation.py`), its tests, `ABLATION_PROTOCOL.md` and `ABLATION_FEASIBILITY.md`. It did **not** run it.
  Running it needs the author's explicit authorization.
- **Challenge cases.** It proposed them with offline tests (`tests/test_challenge_cases.py`,
  `CHALLENGE_DATASET_PROPOSAL.md`). The dataset is unchanged.
- **Reference check.** It checked the paper's references by an automated read of public pages (`REFERENCE_AUDIT.md`).
  Some items need a manual check, as listed there.
- **Diagrams and documents.** It generated the diagrams (`scripts/make_diagrams.py`) and drafted:
  - `THREATS_TO_VALIDITY.md`;
  - `SECURITY_IMPLICATIONS.md`;
  - `FINDINGS_REGISTER.md`;
  - `CONFERENCE_READINESS_REVIEW.md`;
  - `SUBMISSION_CHECKLIST.md`;
  - `README_UPDATE_PROPOSAL.md`;
  - the dated updates to this folder's documents.
- **Commits.** It committed under the author's identity, at her request, without an AI co-author line, and pushed
  the branch. It did not merge into `main`.

What it did not do: edit the paper text or the root README; change the scorer, dataset, prompts, frozen
configuration or any earlier result; take or fabricate screenshots.

Suggested addition to the AI-use statement:

> In a second session the assistant also wrote exploratory audit scripts and documents (statistical audit,
> Setup C audit, failure-mode and paired analyses, reference check) and implemented, but did not run, an ablation
> of Setup C. The author reviewed these before using any of them.

## Update 2026-12-05 (3): the ablation run

The author authorized the 126-trial Setup-C ablation in writing, conditional on at least USD 0.60 of free credit. She
read the Cerebras console balance (USD 3.47) and reported it.

What the assistant then did:

- **Before any call.** It checked that the frozen protocol, input variants, scoring rules, spending controls and tests
  were unchanged.
- **The runs.** It ran the 6-trial pilot, checked it against the protocol's go criterion, and then ran the 120-trial
  evaluation with the project's harness and unchanged scorer. This used **129 API calls**, estimated at **USD 0.3767**
  of free-trial credit.
- **Afterwards.** It wrote and ran `scripts/verify_ablation_run.py`, `scripts/analyze_ablation.py` and
  `tests/test_ablation_results.py`. It drafted `ABLATION_RESULTS.md` and the dated updates to this folder's documents,
  including the interpretation of the results. The author should check that interpretation before using it.

What it did not do:

- change the protocol;
- exclude or re-run any trial;
- enable billing or buy credit;
- run challenge cases, other models or Mem0 extraction;
- edit the paper or the root README;
- merge into `main`.

## Update 2026-12-05 (4): the authority-robustness challenge run

The author asked for one final challenge experiment in writing. The terms were:
- existing Cerebras free-trial credit only;
- at most USD 0.30;
- the Qwen total kept within USD 1.80;
- the dataset and protocol frozen before any call.

What the assistant did:

- **Design and build.** It designed the seven conditions and the base-selection rule. It wrote
  `scripts/build_challenge_dataset.py`, which builds the separate `datasets/challenge*` splits from the frozen files
  and checks every case with the existing policy engine. It also wrote the run, verification and analysis scripts
  and the offline tests. It added three condition labels and two split labels to the schema (additive only).
- **Freeze.** It wrote `CHALLENGE_PROTOCOL.md` and committed it with the dataset before any call (`a4c221c`).
- **Credit.** The runner's credit check used USD 3.09. That figure was derived from the author's earlier console
  reading of USD 3.47 minus the ablation estimate; it is not a fresh reading.
- **Runs.** It ran the 7-trial pilot and checked the functional go criteria. It then ran the 42-trial evaluation:
  52 API calls, estimated USD 0.1822, with 0 failures.
- **Afterwards.** It verified both runs, analysed them, read the traces behind the reported statements, and drafted
  `CHALLENGE_RESULTS.md` and these dated updates, including the interpretation. The author should check that
  interpretation before using it.

What it did not do:
- change the protocol after the freeze;
- exclude or re-run any trial;
- change prompts, the scorer, the simulator or the engine;
- enable billing or buy credit;
- run other models, ablations or Mem0 extraction;
- edit the paper or the root README;
- merge into `main`.
