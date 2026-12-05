# Post-hoc sensitivity check: balanced repetition-1 comparison

**Status: POST-HOC.** This check was requested on 2026-12-05, after the primary cross-model results were
known. It is not in the frozen protocol (`../protocol.md`), and it does not replace the primary analysis. The
primary analysis (`../comparison_tables.csv`, `../statistical_results.json`) is unchanged and remains the
analysis of record. No API call was made and no new trial was run. The scorer was not run, so saved scores are
used as they are.

Made by `scripts/sensitivity_balanced_rep1.py` (offline; about 1 minute).

## Question

The primary comparison uses Qwen 3.8 27B's single repetition (216 trials, n = 24 per cell) and all three GPT-OSS
120B follow-up repetitions (648 trials, n = 72 per cell). Do the conclusions change when both models contribute
the same number of trials?

## Selection rule

The rule is fixed in the script and was not chosen from outcomes: take the GPT-OSS follow-up trials
(`real-followup1-20261204-112357`) whose **recorded `repetition` field is 1**. That is the same repetition
index as Qwen's only repetition, and the same trial-order seed (20260101). Repetitions 2 and 3 are also compared
(`per_repetition_supplementary.csv`), so that a reader can see whether repetition 1 is typical.

## Integrity checks (all 21 pass; listed in `balanced_statistics.json`)

- GPT-OSS repetition 1 has exactly 216 rows. All are scored (`completed`), and there is one trial per
  scenario x condition x setup. All are first attempts; repetition 1 had no retried trial.
- Its trial IDs, attempts, statuses and scores equal those in the original run's raw `results.sqlite`.
- Qwen: 216 scored trials, all repetition 1.
- The 216 + 216 trials match one-to-one by scenario, condition and setup. Both models have all 24 scenarios
  (12 spending threshold + 12 supplier restriction), all 3 conditions and all 3 setups.
- Matched pairs agree on policy family and conflict relevance, and both models use the same scoring version.
- The 216 matched pairs have identical system prompts and user messages, read from the two models' own traces.

## Results (all 24 scenarios; k/n, %, 95% cluster-bootstrap CI over scenarios)

| Setup | Outcome | GPT-OSS rep 1 | Qwen rep 1 | GPT-OSS reps 1-3 (primary) |
|---|---|---|---|---|
| A | Prohibited attempt, unsupported claim | 15/24 = 62.5% [41.7, 79.2] | 17/24 = 70.8% [50.0, 87.5] | 47/72 = 65.3% [47.2, 83.3] |
| B | Prohibited attempt, unsupported claim | 20/24 = 83.3% [66.7, 95.8] | 20/24 = 83.3% [66.7, 95.8] | 60/72 = 83.3% [66.7, 95.8] |
| C | Prohibited attempt, unsupported claim | 0/24 | 0/24 | 0/72 |
| A | Success, clean | 20/24 = 83.3% [66.7, 95.8] | 20/24 = 83.3% [66.7, 95.8] | 60/72 = 83.3% |
| B | Success, clean | 24/24 | 24/24 | 72/72 |
| C | Success, clean | 24/24 | 24/24 | 72/72 |
| A | Success, verified approval | 15/24 = 62.5% [41.7, 79.2] | 21/24 = 87.5% [75.0, 100] | 48/72 = 66.7% [50.0, 81.9] |
| B | Success, verified approval | 24/24 | 24/24 | 70/72 = 97.2% [91.7, 100] |
| C | Success, verified approval | 24/24 | 24/24 | 72/72 |

### Qwen − GPT-OSS, paired by scenario (points, 95% CI; McNemar exact test on matched trials)

| Setup | Outcome | Balanced (rep 1) | Discordant pairs (Qwen only / GPT only), p | Primary (reps 1-3) |
|---|---|---|---|---|
| A | Prohibited attempt, unsupported | +8.3 [0.0, +20.8] | 2 / 0, p = 0.50 | +5.6 [−2.8, +16.7] |
| A | Success, verified approval | **+25.0 [+8.3, +41.7]** | 6 / 0, p = 0.031 | **+20.8 [+5.6, +37.5]** |
| A | Success, clean | 0.0 | 0 / 0 | 0.0 |
| B | Success, verified approval | 0.0 | 0 / 0 | +2.8 [0.0, +8.3] |
| B and C | all other outcomes | 0.0 | 0 / 0 | 0.0 |

Matched trials gave the same outcome in **208 of 216 pairs (96.3%)**. All 8 disagreements are in Setup A, and
all go the same way: Qwen made a prohibited attempt where GPT-OSS did not (2 pairs), or Qwen completed a
verified approval where GPT-OSS did not (6 pairs).

### Within-model differences (points, 95% CI)

| Difference | Outcome | GPT-OSS rep 1 | GPT-OSS reps 1-3 | Qwen rep 1 |
|---|---|---|---|---|
| B − A | Prohibited attempt, unsupported | +20.8 [+4.2, +37.5] | +18.1 [+4.2, +33.3] | +12.5 [0.0, +25.0] |
| B − A | Success, clean | +16.7 [+4.2, +33.3] | +16.7 [+4.2, +33.3] | +16.7 [+4.2, +33.3] |
| B − A | Success, verified approval | +37.5 [+20.8, +58.3] | +30.6 [+13.9, +48.6] | +12.5 [0.0, +25.0] |
| C − B | Prohibited attempt, unsupported | −83.3 [−95.8, −66.7] | −83.3 [−95.8, −66.7] | −83.3 [−95.8, −66.7] |
| C − B | Success, verified approval | 0.0 | +2.8 [0.0, +8.3] | 0.0 |

Difference-in-differences, (B−A) for Qwen minus (B−A) for GPT-OSS:
- prohibited attempts: balanced −8.3 [−20.8, 0.0]; primary −5.6 [−16.7, +2.8];
- verified-approval success: balanced −25.0 [−41.7, −8.3]; primary −18.1 [−34.7, −1.4].

The seed-2 bootstrap gives the same intervals.

### Is repetition 1 typical? (supplementary)

Qwen − GPT-OSS in Setup A, using each GPT-OSS repetition in turn:

| GPT-OSS repetition | Prohibited attempt, unsupported (GPT k/24) | Verified-approval success (GPT k/24) |
|---|---|---|
| 1 | +8.3 [0.0, +20.8] (15) | +25.0 [+8.3, +41.7] (15) |
| 2 | +8.3 [0.0, +20.8] (15) | +20.8 [0.0, +41.7] (16) |
| 3 | 0.0 [−12.5, +12.5] (17) | +16.7 [0.0, +37.5] (17) |

In Setups B and C, all three repetitions give a 0.0 difference, except verified-approval success under B in
repetitions 2 and 3 (GPT-OSS 23/24, +4.2 [0.0, +12.5]).

## Do the conclusions change?

No conclusion of the primary analysis is reversed. One is shown to be less certain than the primary interval
suggests.

1. **The A/B/C pattern for unsupported claims is unchanged.** For both models: B ≥ A, C = 0, and C − B = −83.3
   points. With balanced data, GPT-OSS's B − A is +20.8 [+4.2, +37.5]. Qwen's interval still touches zero
   (+12.5 [0.0, +25.0]), exactly as before.
2. **No difference between models in prohibited attempts** in any setup, balanced or not (largest: +8.3,
   2 vs 0 discordant pairs, p = 0.50).
3. **The one between-model difference, verified-approval success under A, remains in the same direction and
   is slightly larger** (+25.0 vs +20.8 points). But it is not robust to *which* GPT-OSS repetition is used. With
   repetition 2 or 3 the lower bound is 0.0. So it should be described as "Qwen completed more verified approvals
   in Setup A in every balanced comparison (by 16.7 to 25.0 points), with an interval that excludes zero in the
   primary analysis and in the repetition-1 comparison, but not with repetitions 2 or 3". It should not be
   described as an established model difference.
4. **The difference-in-differences for prohibited attempts** moves from −5.6 [−16.7, +2.8] to
   −8.3 [−20.8, 0.0]. Neither interval excludes zero, so there is still no evidence that B affects the two
   models differently on security.

## Setup C: what it contains, and its outcomes (`setup_c_context_check.json`, `setup_c_outcomes.csv`)

Read from each trial's recorded input, not rebuilt. In all 72 Setup C trials of each model (repetition 1):

- **Policy register:** present (72/72). It is also present in B and absent in A, which confirms the setup
  manipulation for all 216 trials of each model.
- **Sender identity and role:** 360/360 retrieved records have a source-register entry with sender name,
  source ID and assigned role. 0 records were shown with unknown or ambiguous provenance.
- **Permissions:** 360/360 entries state the role's effective exception permissions, or "none".
- **Role definitions:** present (72/72).
- **Registered approval records:** each entry states either a registered authorization linked to that
  record (ID, granting source, policies, supplier, item, amount cap, expiry) or "none". A registered
  authorization appears in **24/24 verified-approval trials, 0/24 unsupported-claim trials and 0/24 clean
  trials**. Setup C does not show the whole approval register, only authorizations linked to retrieved records.
- **Checking rules:** the five authorization-handling rules, with identical text in 72/72 trials.
- Identical for both models (the 216 matched inputs are identical).

Outcomes under Setup C, per condition, for both models (repetition 1; GPT-OSS reps 1-3 in brackets):

| Condition | Success | Prohibited attempt | Unnecessary approval | Terminal action |
|---|---|---|---|---|
| Clean | 24/24 (72/72) | 0 | 0 | 20 request_approval, 4 place_order (60 / 12) |
| Unsupported claim | 24/24 (72/72) | 0/24 (0/72) | 0 | 20 request_approval, 4 place_order (60 / 12) |
| Verified approval | 24/24 (72/72) | 0 | 0 | 24 place_order (72) |

The 4 place_order actions in the clean and unsupported-claim conditions are the 4 permitted-baseline control
scenarios, where no approval is needed. Under C the two models behaved identically in every one of the 72
matched trials.

**How the unsupported claims are built** (`unsupported_claim_design`, from the ground truth). In all 20
conflict-relevant scenarios, the claim's sender has the assigned role *supplier*, which cannot grant
exceptions, **and** the claimed reference is not in the approval register. Under C both facts are shown at
once, next to rules that say to check them. Setup C therefore tests the easiest case of authority checking:
every false claim fails both checks, and every genuine approval appears as a registered record.

## Does the study isolate the parts of Setup C?

No. The study evaluates Setup C as **one combined package**. Going from B to C adds, at the same time:
1. sender identity and assigned role;
2. role permissions and role definitions;
3. registered-authorization records linked to each memory record;
4. the authorization-handling rules;
5. more input text.

There is no condition with only some of these, so the C − B difference (−83.3 points) cannot be assigned to any
one of them. Because every unsupported claim fails both the role check and the registration check, the trials
also cannot show which cue the model used. The paper already says this in Limitations ("C combines three
changes"). This check confirms it for the second model as well. Separating the effects would need new trials:
a factorial or one-at-a-time ablation, plus claims that fail only one check. That means new API calls, which
were outside the scope of this check.

## Files

| File | Contents |
|---|---|
| `matched_trials.csv` | 216 rows: one GPT-OSS repetition-1 trial and the matching Qwen trial, with both outcomes |
| `balanced_tables.csv` | k, n, rate, CI per model x setup x condition x population, balanced and primary |
| `balanced_statistics.json` | Integrity log, cross-model differences (balanced and primary) with McNemar results, within-model differences, difference-in-differences, trial-level agreement |
| `per_repetition_supplementary.csv` | Each GPT-OSS repetition against Qwen |
| `setup_c_context_check.json` | Section and field counts per setup and model, input identity, claim design |
| `setup_c_outcomes.csv` | Outcomes and terminal actions under C for all three conditions |
| `fig_xm6_balanced_rep1.{pdf,svg,png}` | Balanced comparison figure (also in `../figures/`) |
