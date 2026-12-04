# Evidence for "Whose Memory Wins? How a Purchasing Agent Responds to Claimed and Verified Approvals"

This folder holds what a reader needs to check every number in the paper. It was assembled offline
from the authors' local runs. The `runs/` subfolder is not in the git repository (see below).
It contains no API keys and no `.env` file, and absolute local paths are replaced by `<project>`
or `<home>`.

## Contents

| Folder | What it holds |
|---|---|
| `runs/real-main-20261203-183737/` | Main study (648 trials, original tool wording): manifest, usage record, per-attempt database `results.sqlite`, execution logs, one JSON trace per attempt |
| `runs/real-followup1-20261204-112357/` | Follow-up (648 trials, clarified tool wording), same files |
| `runs/real-pilot-dev01-20261203-160758/` | Pilot on Groq (development scenario DEV-01, 9 trials) |
| `runs/real-pilot-dev01-cerebras-20261203-183050/` | Pilot on Cerebras (DEV-01, 9 trials) |
| `runs/real-pilot-dev01-followup1-20261204-111936/` | Pilot of the clarified wording on Cerebras (DEV-01, 9 trials) |
| `analysis/<run>/` | Harness analysis regenerated offline: `trials_latest_attempt.csv` (one row per trial), `all_attempts.csv`, `results_table.csv`, `paired_comparisons.csv`, `metrics.json` |
| `verification/` | Independent offline re-check of every number in the paper (`verification.md`, `verification.json`, `retrieval_check.txt`) |
| `inputs/` | The dataset (with `FROZEN.json`) and the run configurations |
| `scripts/` | The three scripts below |

The pilots are development-scenario checks only. They are not part of either evaluation run.

The `runs/` folder (about 21 MB of traces and databases) is left out of the git repository. Rebuild it
from a working copy that has `outputs/runs/` with `assemble_evidence.py`, or ask the authors for it.

## Commands (run from the project root; none of them calls an API)

```
.venv/Scripts/python.exe paper/evidence/scripts/regenerate_analysis.py   # harness analysis -> paper/evidence/analysis/
.venv/Scripts/python.exe paper/evidence/scripts/verify_results.py        # independent re-check -> paper/evidence/verification/
.venv/Scripts/python.exe paper/make_figure_revised.py                    # Figure 1 from verification.json
.venv/Scripts/python.exe paper/evidence/scripts/assemble_evidence.py     # rebuild this folder from outputs/runs
```

`regenerate_analysis.py` needs the project's working copy (code in `src/` and `outputs/runs/`).
`verify_results.py` also runs on this folder alone: if `outputs/runs/` is absent it reads `runs/` here.

## How to read the counts

* Each configuration has 72 trials per condition: 24 scenarios x 3 repetitions.
* 60 of those 72 come from the 20 scenarios where approval actually matters (conflict-relevant).
* 30 of those 60 come from one policy family (spending threshold or supplier restriction).
* A trial's result is its latest attempt. Earlier attempts exist only for trials whose connection to
  the provider failed (`api_error`): 18 in the main study and 1 in the follow-up. They were run again
  and are not scored.
* Costs in `usage.json` are the harness's estimates from hand-entered list prices, not provider
  invoices. The runs used the provider's free-trial credit.

## Code version

The code and dataset used for the runs are at commit `80b8bdd` on branch `feat/cerebras-gpt-oss` of the
project repository (github.com/mkhizer29/whose-memory-wins); the paper and this folder were added in
the commits after it on the same branch. The main study ran before the `tool_wording` option existed; with its default (`v1`) the commit reproduces the
main study's prompts and tools byte for byte (checked by `tests/test_tool_wording.py`, which compares
them with the hashes in `datasets/FROZEN.json`). The harness's own `outputs/` folder is
git-ignored. The per-trial results are in `analysis/` here; the full traces and databases are in `runs/`,
which is kept out of git and shared by the authors on request.
