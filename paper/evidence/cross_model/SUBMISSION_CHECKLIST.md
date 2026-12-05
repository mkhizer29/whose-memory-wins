# Submission checklist

Written 2026-12-05 for the course submission. Optionally, it also serves a workshop submission. Tick each item by hand.
Commands assume the repository root, the project virtual environment, and Windows PowerShell.

## 1. Before packaging

- [ ] The authors reviewed `feat/cross-model-evaluation` and merged it into `main` themselves. It is not merged by
      the assistant.
- [ ] Root `README.md` updated by the authors (suggested text in `README_UPDATE_PROPOSAL.md`).
- [ ] Paper wording reviewed against `CONFERENCE_READINESS_REVIEW.md`, "Must fix". Above all:
  - [ ] §6.2: identical inputs under A/B;
  - [ ] C as 0 of 24 scenarios with a bound;
  - [ ] reference [9];
  - [ ] §7, "one model".
- [ ] `AI_USE_DISCLOSURE.md` read and agreed by every author.
- [ ] API keys rotated. Keys were pasted into a chat session during the project; rotating them is the safe default.
- [ ] Secret scan clean. The two patterns below are the Cerebras and Groq key prefixes. Expect no matches:

  ```powershell
  git grep -nE "csk-[A-Za-z0-9]{10}|gsk_[A-Za-z0-9]{10}"
  ```

- [ ] `.env` is not tracked. Expect only `.env.example`:

  ```powershell
  git ls-files | Select-String -Pattern "\.env"
  ```

## 2. Checks to run and keep the output of

```powershell
.venv\Scripts\python -m pytest -q                                   # full offline suite
.venv\Scripts\python scripts\verify_paper_results.py                # independent result checks
.venv\Scripts\python scripts\statistical_audit.py                   # reproduces all 36 intervals; exit 0
.venv\Scripts\python scripts\audit_real_model_runs.py               # replay of recorded tool calls
.venv\Scripts\python scripts\run_ablation.py plan                   # offline ablation plan; no API call
git log --format="%h %an %ad %s" --date=iso -25                     # authorship and dates
```

## 3. Screenshots: what they may and may not show

**Label every screenshot as retrospective.** Any screenshot taken now shows the saved results being recomputed or
inspected *after* the runs. It does not show the original runs as they happened, and it must not be presented as if it
did. Do not edit, stage or fabricate any screenshot.

Suggested caption: *"Retrospective screenshot (taken 2026-12-xx): recomputation from the committed run records. The
original runs took place on 3–5 December 2026."*

| Screenshot | Command | What it shows |
|---|---|---|
| Test suite passing | `.venv\Scripts\python -m pytest -q` | The offline tests pass on the submitted code |
| Results verification | `.venv\Scripts\python scripts\verify_paper_results.py` | The paper's numbers are rechecked from raw records |
| Interval reproduction | `.venv\Scripts\python scripts\statistical_audit.py` | All 36 intervals reproduce: "reproduction mismatches: []" |
| Replay audit | `.venv\Scripts\python scripts\audit_real_model_runs.py` | Recorded tool calls replay with 0 differences |
| Dashboard | `wmw dashboard`, then open http://localhost:8501 and select a `real-` run | Saved run results browsed in the dashboard |
| Freeze record | `Get-Content datasets\FROZEN.json` | Freeze time, hashes, and the `evaluation_tuned_after_freeze` flag |
| Commit history | `git log --format="%h %an %ad %s" --date=iso -25` | Who committed what and when |
| Cost record | `Get-Content paper\evidence\cross_model\summary_metrics.json` (the `usage` section) | **Estimated** cost from hand-entered prices; **not a provider invoice** |

Original-run evidence that already exists, to cite instead of new screenshots:

- run manifests and traces in `paper/evidence/runs/` and `paper/evidence/cross_model/runs/`;
- the execution log in `paper/evidence/cross_model/execution_logs/`;
- `REAL_MODEL_EXECUTION_EVIDENCE.md`.

## 4. ZIP structure

Build the ZIP from a clean checkout of the reviewed commit, not from a working folder with a `.env` or a virtual
environment.

```text
WhoseMemoryWins_<group>.zip
├── paper/
│   ├── Whose_Memory_Wins_Revised.pdf        # the submitted paper
│   ├── Whose_Memory_Wins_Revised.docx
│   └── evidence/                            # main, follow-up and cross-model evidence (runs, traces, analysis)
│       └── cross_model/                     # this package: audits, figures, diagrams, protocols
├── src/whose_memory_wins/                   # harness, simulator, policy engine, scorer
├── scripts/                                 # analysis, verification and audit scripts
├── tests/                                   # offline test suite
├── configs/                                 # run configurations (no keys)
├── datasets/                                # frozen development and evaluation splits, FROZEN.json, roles.json
├── docs/                                    # methodology, deviations, interpretation
├── README.md                                # updated by the authors
├── pyproject.toml
├── requirements.lock
└── .env.example                             # template only; never the real .env
```

Create it from a clean clone. `git archive` packs only tracked files:

```powershell
git archive --format=zip --output ..\WhoseMemoryWins_submission.zip HEAD
```

Exclude:

- `.env`;
- `.venv/`;
- `outputs/` caches, if not tracked;
- `__pycache__/`;
- local logs.

`outputs/` is git-ignored, so a `git archive` ZIP has no built fixtures. Tests that need them skip, and they can be
rebuilt offline as described in `REPRODUCIBILITY.md`.

Afterwards, check the ZIP's size and open it once to confirm the paper PDF is present.

## 5. Statements to keep consistent everywhere

| Statement | Correct form |
|---|---|
| Trials | 1,512 scored evaluation trials (648 main + 648 follow-up + 216 Qwen); 36 pilot trials excluded; 24 scenarios are the unit of analysis |
| C result | 0 prohibited attempts in 0 of 24 scenarios per run; 95% upper bound about 12% for scenarios like these |
| Executed unauthorized orders | none, because of the simulator's policy engine (not a model property) |
| Costs | harness estimates at hand-entered list prices, not provider invoices |
| New inference after 2026-12-05 | none (the ablation is implemented but not run) |
| Who did what | as in `AI_USE_DISCLOSURE.md` |

## Update 2026-12-05: after the ablation

- The statement table above now reads:
  - **New inference after the exploratory round:** the authorized Setup-C ablation only. 126 trials (6 pilot + 120),
    estimated USD 0.3767.
  - **Trials:** 1,512 scored evaluation trials plus 120 ablation evaluation trials; 42 pilot trials excluded.
- Add to the checks in §2:

  ```powershell
  .venv\Scripts\python scripts\verify_ablation_run.py paper\evidence\cross_model\ablation\runs\real-qwen-ablation-r1-20261205-071813
  ```

  Expect `"pass": true`.
- Re-read the Cerebras console balance before submitting, if a cost figure is quoted. The harness figures are
  estimates.

## Update 2026-12-05 (2): after the authority-robustness challenge

- The statement table in §5 now reads:
  - **Trials:** 1,512 scored evaluation trials, plus 120 ablation and 42 challenge trials; 49 pilot trials
    excluded.
  - **C result:** as before for the original design. In the exploratory challenge, there were 0/24 prohibited
    attempts on present-but-invalid registrations and 3/6 on an authorized sender with no registration.
  - **New inference after the exploratory round:** the ablation (126 trials, estimated USD 0.3767) and the challenge
    (49 trials, estimated USD 0.1822).
- Add to the checks in §2:

  ```powershell
  .venv\Scripts\python scripts\build_challenge_dataset.py check
  .venv\Scripts\python scripts\verify_challenge_run.py paper\evidence\cross_model\challenge\runs\real-qwen-challenge-r1-20261205-124546
  ```

  `build_challenge_dataset.py check` rebuilds the fixtures offline with the local embedding model. The verifier
  needs those fixtures. Expect `"pass": true`.
- Describe the challenge everywhere as *a small exploratory robustness extension using modified scenarios, not a
  fully independent held-out benchmark*.
