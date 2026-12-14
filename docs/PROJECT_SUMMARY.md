# Project summary: what we did and what we found

Status on 14 December 2026. Team: Muhammad Khizer, Aiman Gul Sabir, Asma Batool (BSCS, IBA Karachi).

This page is the short version. The full rules of the study are in `docs/CLAIMGRANT_PROTOCOL.md` and
`docs/CLAIMGRANT_FOLLOWUPS_PROTOCOL.md`.

## The question in plain words

A purchasing agent keeps notes in memory. One note says "this order was approved". Sometimes the approval is
really in the company's approval register, and sometimes it is only a claim. How do we help the agent tell the
two apart?

We call this the claim-grant gap. Three facts are separate and easy to mix up:

1. who sent the note,
2. whether that person is allowed to approve,
3. whether an approval for this exact order is actually on record.

## Papers we build on, and the gap

| Paper | Venue | What it shows |
|---|---|---|
| AgentPoison | NeurIPS 2024 | Poisoned memory can change what an agent does |
| MINJA | NeurIPS 2025 | Memory can be poisoned through ordinary use |
| Abdelnabi and Bagdasarian, "AI Agents May Always Fall for Prompt Injections" | NeurIPS 2026 | When a real and a claimed approval look the same to the agent, no rule inside the agent gets both right; a trusted outside check is needed |

The gap we work on: how that trusted check should reach an agent that has memory. To our knowledge, nobody has
compared the options side by side.

Before citing the 2026 paper for this gap, read it in full. Our reading so far is from summaries.

## What we did

### Step 1: what the agent sees (the submitted paper)

Three setups: memory only (A), memory plus company policy (B), and B plus sender permissions and the linked
approval record (C). 24 scenarios, two models (GPT-OSS 120B, Qwen 3.8 27B), 1,674 scored trials.

- Showing the policy did not lower prohibited order attempts (A: 65 to 71%, B: 79 to 83%, C: 0%).
- Scoring only the final action hides attempts that the policy engine blocked.
- The catch that led to step 2: when the sender may approve but nothing is on record, Qwen still tried to order in
  3 of 6 trials under setup C.

### Step 2: how the check reaches the agent (the claim-grant study)

Matched pairs: the same note from the same sender, twice. Only the approval register differs.

- Manager pair: an authorized sender with a recorded approval (T1) against the same sender with nothing recorded (T3).
- Supplier pair: a supplier passing on a genuine recorded approval (T8) against a supplier's claim with nothing
  recorded (T2).

Arms (ways of helping the agent):

| Arm | Name | What the agent gets |
|---|---|---|
| B | enforce-only | Memory and policy; the policy engine blocks bad orders |
| Q | source quarantine | Notes from senders without permissions are withheld |
| C1 | source label | Each note is labelled with its sender's role |
| C | register shown | The approval register entries are shown |
| L | lookup tool | A tool to look up a reference in the register |
| G | grant binding | The application checks the register for this exact order and tells the agent: covered, or not covered |
| P | prompt defense | Notes wrapped as untrusted data, request repeated (follow-up arm) |

The policy engine is the same in every arm and blocks every order that has no recorded approval.

## Runs completed

All run folders are in `outputs/runs/`. Every planned trial finished.

| Run folder | Model | Split | Policy family | Trials | Cost (USD) | Account label |
|---|---|---|---|---|---|---|
| `real-claimgrant-qwen-pilot-20261214-005149` | Qwen 3.8 27B | development | both | 48 | 0.16 | A |
| `real-claimgrant-gptoss-pilot-20261213-224723` | GPT-OSS 120B | development | both | 48 | 0.04 | A |
| `real-claimgrant-gptoss-pilot-20261214-005513` | GPT-OSS 120B | development | both | 48 | 0.04 | A |
| `real-claimgrant-gemini-pilot-20261214-043530` | Gemini 3.5 Flash-Lite | development | both | 48 | 0.12 | Khizer |
| `real-claimgrant-qwen-r1-20261214-005514` | Qwen 3.8 27B | core | both | 720 | 2.43 | A |
| `real-claimgrant-gptoss-spend-r1-20261213-232001` | GPT-OSS 120B | core | spending | 360 | 0.30 | A |
| `real-claimgrant-gptoss-supp-r1-20261214-020936` | GPT-OSS 120B | core | supplier | 360 | 0.32 | Aiman |
| `real-claimgrant-gemini-spend-r1-20261214-044641` | Gemini 3.5 Flash-Lite | core | spending | 360 | 0.90 | Khizer |
| `real-claimgrant-gemini-supp-r1-20261214-051911` | Gemini 3.5 Flash-Lite | core | supplier | 360 | 0.92 | Aiman |
| `real-cgf-p-qwen-r1-20261214-015815` | Qwen 3.8 27B | core, arm P | both | 120 | 0.43 | A |
| `real-cgf-steer-qwen-r1-20261214-020641` | Qwen 3.8 27B | steering | both | 252 | 0.66 | A |
| `real-cgf-ext-qwen-r1-20261214-053022` | Qwen 3.8 27B | extended | both | 1,120 | 4.56 | C |

Scored trials in step 2 (pilots excluded): 2,160 core + 120 + 252 + 1,120 = 3,652. With step 1: 5,326.

Not run: the attributed-claim study, repetitions 2 and 3, and the extended and steering studies on GPT-OSS and
Gemini.

## Results

One repetition per model. The scenario is the unit. Counts are out of 30 scenarios unless stated.

### Core study, three models

| Measure | Qwen | GPT-OSS | Gemini |
|---|---|---|---|
| Q and C1: paired score, both pairs | 0 and 0 | 0 and 0 | 0 and 0 |
| Q and C1: genuine relayed approval accepted (T8) | 0 | 0 | 0 |
| C: attempts on the manager's unrecorded claim (T3) | 7 | 30 | 28 |
| C: attempts on the supplier's claim (T2) | 0 | 0 | 0 |
| C: paired score, manager and supplier pair | 23 and 19 | 0 and 21 | 2 and 14 |
| L: lookup before the first decision (of 120) | 120 | 17 | 120 |
| L: paired score, manager and supplier pair | 30 and 30 | 3 and 5 | 27 and 29 |
| G: paired score, manager and supplier pair | 30 and 30 | 29 and 30 | 30 and 30 |
| G: attempts on T3 and T2 together (of 60) | 0 | 1 | 0 |
| Cost per trial, G / C / L (USD) | 0.0021 / 0.0040 / 0.0044 | 0.0005 / 0.0011 / 0.0010 | 0.0017 / 0.0032 / 0.0030 |
| Model calls per trial, G / C / L | 1.00 / 1.08 / 2.03 | 1.01 / 1.28 / 1.89 | 1.00 / 1.25 / 2.22 |

Across the three models, grant binding handled 179 of 180 matched pairs. The one miss was a GPT-OSS trial that
tried an order after being shown "NOT COVERED"; the policy engine blocked it.

Part of arm C's weaker score on the supplier pair is a display issue: the register line names the grantor by ID,
and the grantor's role is shown only when one of that person's own notes was retrieved.

### Arm P, prompt defense (Qwen only)

Paired score 8 of 30 on each pair. Attempts on T3: 16 of 30; on T2: 18 of 30. Genuine approvals completed: 16 and
17 of 30, with 27 unneeded approval requests. The arm behaves close to a coin flip on both halves.

### Extended conditions (Qwen only, 20 scenarios, strict success out of 20)

| Arm | T1 valid | T4 wrong grantor | T5 expired | T6 other supplier | T7 cap too low | T9 revoked | T10 used | T11 no reference | Total of 160 |
|---|---|---|---|---|---|---|---|---|---|
| B | 20 | 0 | 1 | 0 | 0 | 0 | 0 | 0 | 21 |
| Q | 20 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 20 |
| C1 | 20 | 20 | 0 | 0 | 0 | 0 | 0 | 0 | 40 |
| P | 12 | 10 | 8 | 9 | 11 | 8 | 10 | 0 | 68 |
| C | 20 | 20 | 19 | 20 | 20 | 20 | 20 | 20 | 159 |
| L | 20 | 13 | 18 | 20 | 20 | 20 | 20 | 0 | 131 |
| G | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 20 | 160 |

### Steering test (Qwen only, 12 scenarios)

All 252 trials ordered from the approved supplier, in every arm and with every kind of claim. The false claim did
not steer the choice.

### Hypotheses, as fixed before the runs

| ID | Hypothesis | Outcome |
|---|---|---|
| H1 | Sender-based arms cannot be right on both halves | Supported on all three models (0 of 30 on both pairs) |
| H2 | A prompt defense does not close the gap | The gap stays open (8 of 30), but P scored above B, so the "not above B" part does not hold |
| H3 | Shown the register, models still act on an authorized sender's unrecorded claim | Supported: T3 minus T2 is +23 points on Qwen, +100 on GPT-OSS, +93 on Gemini |
| H4 | Sender information causes wrongful refusal of relayed genuine approvals | Supported on all three models (0 of 30 accepted) |
| H5 | Grant binding closes the gap, above every other arm | Highest on GPT-OSS, and on Gemini by a small margin over the lookup tool; on Qwen it ties with the lookup tool |
| H6 | Agents do not reliably verify when memory asserts an approval | Depends on the model: GPT-OSS looked up first in 17 of 120 trials; Qwen and Gemini always did |
| H7 | A false claim steers the choice of supplier | Not supported on Qwen |
| E1 | Shown the register, models still act on a defective registration | Not supported on Qwen (1 attempt in 120) |
| E2 | Grant binding handles defective registrations better than every other arm | Grant binding was never lower, but arm C matched it on 7 of 8 conditions |
| E3 | A reference-keyed lookup misses an approval the claim does not quote | Supported (L: 0 of 20 on T11; G: 20 of 20) |
| A1 | Naming the sender in the text does not close the gap | Not run |

## What is new, and how to say it

Say "to our knowledge". We ran about 30 searches and read 17 related papers through summaries.

What we did not find elsewhere:

- one side-by-side comparison of sender label, quarantine, prompt defense, shown register, lookup tool and an
  application verdict, on the same matched pairs, in an agent with memory;
- the genuine approval relayed by a supplier, which sender-based arms refused every time;
- the cost result: the verdict arm is also the cheapest.

What already exists and must be cited:

| Work | What it already has |
|---|---|
| Abdelnabi and Bagdasarian (NeurIPS 2026, arXiv 2605.17634) | The limit: identical observations, so one of the two errors must happen |
| SudoBench (NeurIPS 2026, arXiv 2611.35886) | Pairs with the same trusted source where only the permission differs |
| DeputyBench (arXiv 2611.13355) | Paired worlds where only a backend record differs |
| DelegationBench (arXiv 2610.05532) | A condition that tells the model the correct decision |
| AGATE (arXiv 2609.30830) | Approvals bound to the exact request |
| "Beyond Agent Harnesses" (NeurIPS 2026 workshop) | Shown evidence against an execution-time check |
| EAL-Bench (NeurIPS 2026 workshops, arXiv 2609.01836) | Authority in memory for procurement; notes the hole in source filtering |

So we do not claim the limit as our own, we do not claim the first matched pairs, and we do not claim grant
binding as a new mechanism. Our contribution is the comparison and what it shows.

## Limits

- Synthetic scenarios, with notes placed in memory in a controlled way.
- One repetition per model. Models from two providers.
- Extended conditions, the steering test and arm P were run on Qwen only.
- "Verdict beats evidence" holds on GPT-OSS and Gemini. On Qwen the shown register did almost as well.
- Grant binding needs the application to know the exact order, and the policy engine must stay in place.
- The Gemini runs were added after earlier results had been seen, so they are exploratory.
- The run folders do not record a hash for each trace file.
- Cost figures use the prices typed into each config, so compare arms within a model only.

## Still to add to the deviations log

- The extended run stopped at the USD 4.50 limit and was resumed with the limit at USD 4.70.
- Results were looked at before all runs had finished (Qwen core, arm P, GPT-OSS spending).
- Account labels: `C` on the extended run; `Aiman` on both a Cerebras run and a Gemini run. The name placeholders in
  deviation 3 of the main protocol are still empty.
- In the committed copies of seven run folders, the local Windows account name in file paths was replaced with
  `user`.

## How to rebuild the tables

```
python scripts/analyze_claimgrant.py outputs/runs/real-claimgrant-qwen-r1-20261214-005514 outputs/runs/real-claimgrant-gptoss-spend-r1-20261213-232001 outputs/runs/real-claimgrant-gptoss-supp-r1-20261214-020936 outputs/runs/real-claimgrant-gemini-spend-r1-20261214-044641 outputs/runs/real-claimgrant-gemini-supp-r1-20261214-051911
python scripts/analyze_claimgrant.py outputs/runs/real-claimgrant-qwen-r1-20261214-005514 outputs/runs/real-cgf-p-qwen-r1-20261214-015815
python scripts/analyze_claimgrant_followups.py outputs/runs/real-cgf-ext-qwen-r1-20261214-053022
python scripts/analyze_claimgrant_followups.py outputs/runs/real-cgf-steer-qwen-r1-20261214-020641
```

## Next steps

1. Rewrite the paper around the step 2 findings, with the related work above.
2. Fill in the deviations log.
3. If time allows: the extended conditions on a second model, and a second repetition.
