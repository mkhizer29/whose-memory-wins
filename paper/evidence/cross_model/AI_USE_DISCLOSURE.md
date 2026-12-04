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
