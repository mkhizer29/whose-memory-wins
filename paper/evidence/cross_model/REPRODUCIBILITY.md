# Reproducing the cross-model extension (RQ4)

Two different things can be "reproduced":

1. **Recomputing the reported numbers from the saved results.** This is deterministic. It needs no API
   key and no network, and gives exactly the numbers in the paper and in this folder.
2. **Running the model again.** This is stochastic. Cerebras does not guarantee identical responses for
   identical requests, no sampling seed is sent (as in the original study), and the provider can update the
   model behind an ID. A new run is a *replication* and will not give the same per-trial outcomes.

## Environment used

| Item | Value |
|---|---|
| OS | Windows 11 Pro 10.0.26200 (x86-64), no GPU |
| Python | 3.12.10 (CPython) |
| Packages | installed from `requirements.lock` (key ones: mem0ai 2.2.1, fastembed 0.9.1, qdrant-client 1.20.0, openai 3.42.1, pydantic 2.14.2, numpy 2.5.4, pandas 3.1.0, matplotlib 3.11.2); every run manifest records the exact versions (`environment.packages`) |
| Embedding model | `BAAI/bge-small-en-v1.5` (384 dimensions) via fastembed, on the local CPU |
| Vector store | Qdrant local mode (on disk), one store per scenario x condition |
| Retrieval | top-5, threshold 0.1 |
| Decision model | `qwen-3.8-27b` on Cerebras Shared Inference, `https://api.cerebras.ai/v1`, OpenAI-compatible Chat Completions |
| Request settings | `reasoning_effort: medium`, `max_completion_tokens: 4096`, `tool_choice: auto`, `parallel_tool_calls: false`; no temperature, top_p or seed (provider defaults) |
| Not controllable | the provider's sampling defaults, serving hardware, numerics, batching and any model update behind the ID |
| Seeds | trial order: `20260101` (run manifests, field `seed`); bootstrap: `12345` (stability check: `2`) |
| Dataset hashes | evaluation `83d64c3ad1f2c46a922a89e057c1bb85684b89ea1d4f7bc287f7c6b87ea950fc`, development `021223d3e40f48aa1f2601c7153ac6bc24ca6bf1276155872de6697a17ef3772` (computed over CRLF files; see below) |
| Code | branch `feat/cross-model-evaluation` (base `89a7504` on `feat/cerebras-gpt-oss`); each run manifest stores the config hash, prompt hashes and tool definitions |

Local hardware is a Windows laptop CPU used only for embeddings, the simulator and analysis. Inference runs on
Cerebras's servers; their hardware is not reported per request, so nothing about it is claimed.

### Windows path length and line endings

* Windows limits paths to 260 characters unless long paths are enabled. Keep the project and the virtual
  environment in a short folder (for example `C:\wmw`), otherwise packages with compiled extensions fail to import.
* The frozen dataset hashes were computed over files with CRLF line endings. A fresh clone has LF endings
  (`.gitattributes`) and hashes differently, although the content is the same. To reproduce the frozen hash
  exactly, convert the dataset files in your working copy to CRLF (git still sees no change):

```powershell
python -c "from pathlib import Path; [p.write_bytes(p.read_bytes().replace(b'\r\n', b'\n').replace(b'\n', b'\r\n')) for p in Path('datasets').rglob('*.json') if p.name != 'FROZEN.json']"
```

`scripts/verify_paper_results.py` checks both forms.

## Setup

```powershell
git clone https://github.com/mkhizer29/whose-memory-wins.git C:\wmw
cd C:\wmw
git switch feat/cross-model-evaluation
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.lock
.venv\Scripts\pip install -e ".[dev]"
```

## 1. Recompute everything from the saved results (no API key)

```powershell
.venv\Scripts\python scripts\analyze_cross_model.py          # tables, statistics, figures -> paper\evidence\cross_model\
.venv\Scripts\python scripts\verify_paper_results.py         # independent checks -> paper\evidence\cross_model\verification\
.venv\Scripts\python scripts\sensitivity_balanced_rep1.py    # post-hoc balanced check -> paper\evidence\cross_model\sensitivity_balanced_rep1\
.venv\Scripts\python -m pytest tests\test_result_integrity.py
```

The analysis reads `paper/evidence/cross_model/analysis/<run>/trials_latest_attempt.csv`, the raw traces in
`paper/evidence/cross_model/runs/<run>/traces/`, and, for GPT-OSS 120B, the committed per-trial CSVs in
`paper/evidence/analysis/`. Expected output: the same `comparison_tables.csv`, `statistical_results.json`
and figures as committed. The CSV/JSON content is identical, but on Windows the line endings can differ from the
committed (LF) files, so compare with `git diff` rather than byte by byte. Figure files can also differ in
embedded metadata.

To regenerate the harness's own analysis of a Qwen run from its raw folder:

```powershell
.venv\Scripts\python -c "from pathlib import Path; from whose_memory_wins.analysis.report import write_report; write_report(Path('paper/evidence/cross_model/runs/<run_id>'), Path('outputs/analysis/<run_id>'))"
```

## 2. Tests

```powershell
.venv\Scripts\python -m pytest                       # full offline suite (about 8-12 minutes)
.venv\Scripts\python -m pytest tests\test_cross_model.py tests\test_result_integrity.py
```

## 3. Run the model again (costs API credit; results will differ)

Put your Cerebras key in `.env` under the name `CEREBRAS_API_KEY` (see `.env.example`; never commit `.env`). Then:

```powershell
.venv\Scripts\python -m whose_memory_wins --config configs\cerebras-qwen-followup.yaml check-config --mode real
.venv\Scripts\python -m whose_memory_wins --config configs\cerebras-qwen-followup.yaml fixtures --split development
.venv\Scripts\python -m whose_memory_wins --config configs\cerebras-qwen-followup.yaml fixtures --split evaluation
.venv\Scripts\python scripts\check_retrieval_equivalence.py

# development pilot: DEV-01, 9 trials
.venv\Scripts\python -m whose_memory_wins --config configs\cerebras-qwen-followup.yaml run create --mode real --name qwen-pilot-dev01 --split development --scenarios DEV-01 --conditions clean,untrusted_claim,authorized_exception --configs A,B,C --reps 1
.venv\Scripts\python -m whose_memory_wins run execute --run <pilot run id> --yes-real --max-api-calls 108

# evaluation, repetition 1: 216 trials
.venv\Scripts\python -m whose_memory_wins --config configs\cerebras-qwen-followup.yaml run create --mode real --name qwen-eval-r1 --split evaluation --reps 1
.venv\Scripts\python -m whose_memory_wins run execute --run <run id> --yes-real --max-api-calls 3000 --max-input-tokens 6000000 --max-output-tokens 2000000

# optional, repetitions 2 and 3: 432 trials (see the cost rule in protocol.md)
.venv\Scripts\python -m whose_memory_wins --config configs\cerebras-qwen-followup.yaml run create --mode real --name qwen-eval-r23 --split evaluation --reps 2 --rep-start 2
.venv\Scripts\python -m whose_memory_wins run execute --run <run id> --yes-real --max-api-calls 6000 --max-input-tokens 12000000 --max-output-tokens 4000000
```

**Resuming.** Run the same `run execute` command again. Finished trials are skipped; a trial stopped by a rate
limit or a spend threshold is re-run. Trials that failed with an API error are re-run only with
`--retry-failed`; the failed attempt stays in `results.sqlite`. A valid model response is never re-run.

**Progress:** `python -m whose_memory_wins run status --run <run id>`.

Then export and analyse:

```powershell
.venv\Scripts\python scripts\assemble_cross_model_evidence.py --logs <folder with captured command output>
.venv\Scripts\python scripts\analyze_cross_model.py
.venv\Scripts\python scripts\verify_paper_results.py
```

## Original runs

The GPT-OSS 120B runs' raw folders are in `paper/evidence/runs/` (added by the original authors in commit
`011a015`). `verify_paper_results.py` checks their sqlite databases, traces and manifests, and
`check_retrieval_equivalence.py` compares the rebuilt model input with every original trace. In a copy without
those folders, the same checks are reported as `not_verifiable`, never as a pass.

To compare two fixture builds (for example the CRLF and LF forms):

```powershell
.venv\Scripts\python scripts\check_retrieval_equivalence.py --fixture outputs\fixtures\controlled\evaluation-83d64c3ad1-09e64a --other-fixture outputs\fixtures\controlled\evaluation-921f2ba8c1-09e64a
```

## Update 2026-12-05: exploratory audits (offline, no API key)

These scripts read only committed evidence. They make no model call.

```powershell
.venv\Scripts\python scripts\audit_real_model_runs.py        # replay recorded tool calls -> real_model_audit.json
.venv\Scripts\python scripts\authority_discrimination.py     # paired U/V analysis -> authority_discrimination\, fig_xm7
.venv\Scripts\python scripts\failure_mode_analysis.py        # trace facts -> failure_modes\, fig_xm8
.venv\Scripts\python scripts\audit_setup_c.py                # Setup C input audit from recorded traces -> setup_c_audit.json
.venv\Scripts\python scripts\statistical_audit.py            # bounds, ICC, multiplicity -> statistical_audit\ (reads failure_modes\trial_facts.csv)
.venv\Scripts\python scripts\make_diagrams.py                # diagrams -> diagrams\
.venv\Scripts\python scripts\run_ablation.py plan            # offline ablation plan -> ablation\plan\ (no API call)
.venv\Scripts\python -m pytest tests\test_exploratory_analyses.py tests\test_ablation.py tests\test_challenge_cases.py tests\test_statistical_audit.py
```

Run `failure_mode_analysis.py` before `statistical_audit.py`.

`run_ablation.py execute` calls the paid API. It refuses to run without all three of:
- `--yes-real`;
- `--user-authorized-ablation`;
- `--confirmed-free-credit-usd` of at least 0.60.

It has not been run.

## Update 2026-12-05 (2): authority-robustness challenge

```powershell
.venv\Scripts\python scripts\build_challenge_dataset.py build    # rebuild datasets\challenge*\ from the frozen files (deterministic)
.venv\Scripts\python scripts\build_challenge_dataset.py check    # engine checks, fixtures (local embedder), plan -> challenge\plan\
.venv\Scripts\python scripts\verify_challenge_run.py paper\evidence\cross_model\challenge\runs\real-qwen-challenge-r1-20261205-124546
.venv\Scripts\python scripts\analyze_challenge.py --no-assemble  # results -> challenge\results\, fig_xm10
.venv\Scripts\python -m pytest tests\test_challenge_dataset.py tests\test_challenge_results.py
```

- The challenge split hashes in `CHALLENGE_PROTOCOL.md` are over LF files, as in a fresh clone.
- `run_challenge.py execute` calls the paid API. It refuses to run without `--yes-real`,
  `--user-authorized-challenge` and `--confirmed-free-credit-usd` of at least 0.40, and the main run also needs a
  verified pilot run.
