# Proposal: updating the root README (for the authors to apply)

Written 2026-12-05. The authors said they will update the root `README.md` themselves, so it is **not edited** on this
branch. This file lists the outdated statements and offers replacement text. Line numbers refer to `README.md` at
commit `27b36cb` or later on `feat/cross-model-evaluation`.

## Suggested replacement for "Project status" (lines 42–53)

```markdown
## Project status

| Item | State |
|---|---|
| Harness, simulator, scorer, analysis, dashboard | Implemented; offline test suite passes (175 passed, 1 skipped; the skipped test calls the real API and runs only when opted in) |
| Scoring rules | Version 2 throughout (see [below](#scoring-rules-and-their-versions)) |
| Dataset | 6 development + 24 evaluation scenarios, **frozen 2026-12-03** (`datasets/FROZEN.json`). The evaluation split was reused for the follow-up and the cross-model run after the freeze; this is recorded there and in `docs/DEVIATIONS_AND_LIMITATIONS.md` |
| Decision models | **GPT-OSS 120B** on Cerebras (main study and follow-up; pilots on Groq and Cerebras), and **Qwen 3.8 27B** on Cerebras (cross-model replication) |
| Real runs | Main study 648 trials (3–4 Dec 2026); follow-up with clarified tool wording 648 trials (4 Dec); Qwen replication 216 trials (5 Dec); exploratory Setup-C ablation on Qwen, 120 trials (5 Dec). 1,512 scored evaluation trials in the main comparisons plus 120 ablation trials; the 42 pilot trials (36 + 6) are excluded from all results |
| Results and evidence | `paper/evidence/` (main and follow-up) and `paper/evidence/cross_model/` (replication, audits, verification). Start with `paper/evidence/cross_model/FINDINGS_REGISTER.md` |
| Cost | Harness estimates at hand-entered list prices, paid from free-trial credit: about USD 0.47 (main), 0.43 (follow-up), 0.61 (Qwen, including its pilot), 0.38 (ablation, including its pilot). Not provider invoices |
| Not run | Track 2 (Mem0 LLM extraction) end to end; the proposed challenge cases. No further experiments are planned |

The offline **mock** model is used only by the tests and `wmw demo`, to check that the software works. Its outcomes
say nothing about any real model. Real results are in run folders whose IDs start with `real-`.
```

## Other outdated or machine-specific statements

| Line(s) | Current text (abridged) | Problem | Suggested change |
|---|---|---|---|
| 31–32 | Table of contents: "Running the main study on Groq" before "…on Cerebras" | The study ran on Cerebras | Put Cerebras first, or label the Groq section "alternative provider" |
| 46 | "84 passed, 1 skipped" | Out of date. The base commit gives 103; this branch gives 175 passed, 1 skipped | Use the current count, or say "passes; see `paper/evidence/cross_model/execution_record.md`" |
| 48 | "**not yet frozen**" | Frozen 2026-12-03 | See the status table above |
| 49 | GPT-OSS on **Groq**; "one model for the whole study" | Cerebras was used for the main study; two models now | See the status table |
| 50 | "**None executed yet**" | Three real evaluation runs exist | See the status table |
| 52–53 | "Every result produced so far comes from the offline mock model" | Wrong now | See the mock paragraph above |
| 58, 123, 209 | `cd C:\Users\Bilal\Documents\Memory_authority` | A teammate's local path | `cd <path-to-your-clone>` |
| 61 | "offline test suite (about 6 minutes)" | Took 162 s on the final 2026-12-05 run and 600 s on an earlier run; timing varies | "a few minutes" |
| 104 | "GPT-OSS 120B via Groq, or offline MOCK" | Cerebras was the provider used; Qwen was added | "GPT-OSS 120B or Qwen 3.8 27B (Cerebras), or offline MOCK" |
| 138 | "Real mode uses Groq…" | The default config is Groq, but the study used Cerebras configs | Name `configs/cerebras.yaml`, `cerebras-followup.yaml` and `cerebras-qwen-followup.yaml` as the study's configs |
| 149 | "the study uses one model only" | Two models now | "The main study used GPT-OSS 120B; a replication used Qwen 3.8 27B" |
| 160, 229 | "over several days" / "Expect it to take several days on the free plan" | True for Groq's free plan; each Cerebras run finished within one or two calendar days (paper §4.8) | Qualify as "on Groq's free plan" |
| 258 | "Report results as observed with GPT-OSS 120B on Groq" | Provider | "…on Cerebras" |
| 315 | "The tests use synthetic traces, a fake provider and the mock model" | Some tests now read committed real-run evidence offline (integrity, statistical audit, exploratory analyses) | Add: "some tests read the committed real-run evidence; none calls a paid API" |
| 333 | "providers (Groq, Anthropic, mock)" | Cerebras is missing | "providers (Groq, Cerebras, Anthropic, mock)" |
| 387 | "One model (GPT-OSS 120B on Groq)…" | Out of date | Point to paper §7 and `paper/evidence/cross_model/THREATS_TO_VALIDITY.md` |

## Other documents with outdated status lines (also left for the authors)

- `docs/INTEGRATION_STATUS.md`, around lines 17–26: says the real model "has never been called against the live API".
  The live runs are now recorded in `paper/evidence/runs/` and `paper/evidence/cross_model/runs/`.
- `docs/DEVIATIONS_AND_LIMITATIONS.md`, line 8: "Dataset frozen before results | Not frozen yet". `FROZEN.json`
  records the freeze on 2026-12-03. Per the project's rule, append a dated note rather than overwrite the row.

## Suggested short "Results at a glance" section

```markdown
## Results at a glance (see the paper and paper/evidence/cross_model/FINDINGS_REGISTER.md)

- With memory only (A) or the policy shown (B), the agent attempted prohibited orders in most conflict-relevant
  unsupported-claim cases (GPT-OSS 47/60 and 60/60 in the follow-up; Qwen 17/20 and 20/20).
- With source, role and registered-approval records (C), no prohibited attempts were seen: 0 of 24 scenarios in
  each run, a 95% upper bound of about 12%. C's input makes the answer readable from one cue, so this does not
  test harder authority cases. An exploratory ablation showed either record alone (sender role, or approval register)
  reproduces C, while the checking rules alone made the model escalate every request (0/20 genuine approvals completed).
- No unauthorized order was executed in any trial, because the simulator's policy engine blocked every one.
- Under A and B the genuine and forged approval versions are identical input, so success on genuine approvals there
  reflects how readily the model acts on claims, not whether it recognises authority.
```

## Update 2026-12-05 (2)

The counts above were updated after the authorized ablation run. The final offline test suite is 175 passed, 1 skipped (`paper/evidence/cross_model/execution_logs/full_test_suite_20261205_final.log`).

## Update 2026-12-05 (3): after the authority-robustness challenge

Replace these rows of the suggested status table:

| Item | State |
|---|---|
| Real runs | Main study 648 trials (3–4 Dec 2026); follow-up with clarified tool wording 648 (4 Dec); Qwen replication 216 (5 Dec); exploratory Setup-C ablation on Qwen 120 (5 Dec); exploratory authority-robustness challenge on Qwen, Setup C, 42 (5 Dec). That is 1,512 scored evaluation trials in the main comparisons, plus 120 ablation and 42 challenge trials. The 49 pilot trials (36 + 6 + 7) are excluded from all results |
| Cost | Harness estimates at hand-entered list prices, paid from free-trial credit: about USD 0.47 (main), 0.43 (follow-up), 0.61 (Qwen, including its pilot), 0.38 (ablation, including its pilot), 0.18 (challenge, including its pilot). Not provider invoices |
| Dataset | As above, plus a separate exploratory challenge split (`datasets/challenge/`, 6 scenarios x 7 conditions, built from evaluation scenarios after the results; not held out). The frozen splits are unchanged |
| Not run | Track 2 (Mem0 LLM extraction) end to end; challenge cases CH4, CH5 and CH8–CH12; other models on the challenge. No further experiments are planned |

Use the test count "195 passed, 1 skipped" (final offline suite after the challenge, `paper/evidence/cross_model/execution_logs/full_test_suite_20261205_challenge.log`).

Add to "Results at a glance":

```markdown
- An exploratory challenge (Qwen, Setup C, 42 trials on modified scenarios) refused all 24 registrations that were
  present but invalid (expired, wrong supplier, cap too low, granted by an unauthorized role). But it first tried
  to place the order in 3 of 6 cases where an authorized sender's claim had no registration; the engine blocked
  each one. The original C result relied on authority cues that always agreed.
```

## Update 2026-12-05 (4): applied to the root README

At the authors' request, the root `README.md` was updated on `feat/cross-model-evaluation` with the status table
(as amended in Update 3), the "Results at a glance" section (including the challenge bullet) and the line-level
changes listed above. The text above is kept as the record of what was proposed.
