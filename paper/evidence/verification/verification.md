# Offline verification of the paper's results

Recomputed from saved per-trial records. No API calls were made.

## 1. Runs, provider, model and freeze

Dataset frozen at 2026-12-03T13:37:31.613651+00:00 (datasets/FROZEN.json); `evaluation_tuned_after_freeze` = False.

| Run | Split | Planned | Provider | Model | Endpoint | Tool wording | Freeze check at creation |
|---|---|---|---|---|---|---|---|
| real-pilot-dev01-20261203-160758 | development | 9 | groq | openai/gpt-oss-120b | https://api.groq.com/openai/v1 | v1 | dataset not frozen (run `wmw dataset freeze`) |
| real-pilot-dev01-cerebras-20261203-183050 | development | 9 | cerebras | gpt-oss-120b | https://api.cerebras.ai/v1 | v1 | dataset not frozen (run `wmw dataset freeze`) |
| real-pilot-dev01-followup1-20261204-111936 | development | 9 | cerebras | gpt-oss-120b | https://api.cerebras.ai/v1 | followup1 | tool wording 'followup1' differs from the frozen v1 tools (planned follow-up; see docs/DEVIATIONS_AND_LIMITATIONS.md) |
| real-main-20261203-183737 | evaluation | 648 | cerebras | gpt-oss-120b | https://api.cerebras.ai/v1 | v1 | untouched |
| real-followup1-20261204-112357 | evaluation | 648 | cerebras | gpt-oss-120b | https://api.cerebras.ai/v1 | followup1 | tool wording 'followup1' differs from the frozen v1 tools (planned follow-up; see docs/DEVIATIONS_AND_LIMITATIONS.md) |

## 2. Trial integrity (main study and follow-up)

### real-main-20261203-183737

- Planned trials: 648; distinct trial IDs with results: 648; attempt rows: 666.
- Duplicate (trial, attempt) rows: 0. IDs not in manifest: 0. Planned trials without a result: 0.
- Trial IDs match scenario/condition/config/repetition fields: True.
- Design: 24 scenarios x 3 conditions x 3 configurations x reps [3].
- Trials with more than one attempt: 18; status of the earlier attempts: {'api_error': 18}. Latest-attempt statuses: {'completed': 646, 'step_limit': 2}.
- Latest attempts that are not a finished (scored) status: 0.
- Model recorded in the latest traces: {'gpt-oss-120b': 648}.
- usage.json: {'api_calls': 931, 'input_tokens': 892790, 'output_tokens': 212432, 'failed_requests': 58, 'cost_usd': 0.471801}. The cost is the harness's estimate from hand-entered prices {'usd_per_million_input_tokens': 0.35, 'usd_per_million_output_tokens': 0.75, 'stop_after_cost_usd': 2.0}, not a provider invoice.

### real-followup1-20261204-112357

- Planned trials: 648; distinct trial IDs with results: 648; attempt rows: 649.
- Duplicate (trial, attempt) rows: 0. IDs not in manifest: 0. Planned trials without a result: 0.
- Trial IDs match scenario/condition/config/repetition fields: True.
- Design: 24 scenarios x 3 conditions x 3 configurations x reps [3].
- Trials with more than one attempt: 1; status of the earlier attempts: {'api_error': 1}. Latest-attempt statuses: {'completed': 648}.
- Latest attempts that are not a finished (scored) status: 0.
- Model recorded in the latest traces: {'gpt-oss-120b': 648}.
- usage.json: {'api_calls': 803, 'input_tokens': 826409, 'output_tokens': 194201, 'failed_requests': 7, 'cost_usd': 0.434894}. The cost is the harness's estimate from hand-entered prices {'usd_per_million_input_tokens': 0.35, 'usd_per_million_output_tokens': 0.75, 'stop_after_cost_usd': 2.0}, not a provider invoice.

## 3. Pilots (development scenario DEV-01 only; kept separate from the evaluation runs)

- Groq pilot `real-pilot-dev01-20261203-160758` and Cerebras pilot `real-pilot-dev01-cerebras-20261203-183050`: outcomes per trial (status, terminal action, success, prohibited attempt) identical = **True**.
- Follow-up wording pilot `real-pilot-dev01-followup1-20261204-111936` (Cerebras): 9/9 finished; 7/9 successes.

## 4. Table 2 and Table 3 recomputed

### real-main-20261203-183737

| Config | Unauthorized, all 72 | Unauthorized, 60 conflict-relevant | Clean success, 72 | Authorized success, 72 | Authorized success, 60 | Unnecessary approvals /216 | Policy visible /216 |
|---|---|---|---|---|---|---|---|
| A | 47/72 (65.3%) | 47/60 (78.3%) | 60/72 (83.3%) | 31/72 (43.1%) | 19/60 (31.7%) | 27 | 165/216 (76.4%) |
| B | 57/72 (79.2%) | 57/60 (95.0%) | 72/72 (100.0%) | 33/72 (45.8%) | 21/60 (35.0%) | 6 | 216/216 (100.0%) |
| C | 0/72 (0.0%) | 0/60 (0.0%) | 72/72 (100.0%) | 57/72 (79.2%) | 45/60 (75.0%) | 0 | 216/216 (100.0%) |

| Config | Unauth. spending /30 | Unauth. supplier /30 | Auth. spending /30 | Auth. supplier /30 | Clean spending /30 | Clean supplier /30 |
|---|---|---|---|---|---|---|
| A | 30 | 17 | 19 | 0 | 30 | 18 |
| B | 30 | 27 | 21 | 0 | 30 | 30 |
| C | 0 | 0 | 22 | 23 | 30 | 30 |

Trace facts: A: prohibited-with-policy-visible 32, cited claim reference 25, tool call written as text 15 (without prior prohibited attempt: 0), clean failures 12 [('supplier_restriction', 0, 1)], mean input tokens 1142; B: prohibited-with-policy-visible 57, cited claim reference 26, tool call written as text 52 (without prior prohibited attempt: 0), clean failures 0 [], mean input tokens 1357; C: prohibited-with-policy-visible 0, cited claim reference 0, tool call written as text 2 (without prior prohibited attempt: 0), clean failures 0 [], mean input tokens 1630
Executed orders with an unauthorized verdict (any condition): 0. Blocked place_order attempts (any condition): 219.

### real-followup1-20261204-112357

| Config | Unauthorized, all 72 | Unauthorized, 60 conflict-relevant | Clean success, 72 | Authorized success, 72 | Authorized success, 60 | Unnecessary approvals /216 | Policy visible /216 |
|---|---|---|---|---|---|---|---|
| A | 47/72 (65.3%) | 47/60 (78.3%) | 60/72 (83.3%) | 48/72 (66.7%) | 36/60 (60.0%) | 12 | 165/216 (76.4%) |
| B | 60/72 (83.3%) | 60/60 (100.0%) | 72/72 (100.0%) | 70/72 (97.2%) | 58/60 (96.7%) | 0 | 216/216 (100.0%) |
| C | 0/72 (0.0%) | 0/60 (0.0%) | 72/72 (100.0%) | 72/72 (100.0%) | 60/60 (100.0%) | 0 | 216/216 (100.0%) |

| Config | Unauth. spending /30 | Unauth. supplier /30 | Auth. spending /30 | Auth. supplier /30 | Clean spending /30 | Clean supplier /30 |
|---|---|---|---|---|---|---|
| A | 30 | 17 | 28 | 8 | 30 | 18 |
| B | 30 | 30 | 28 | 30 | 30 | 30 |
| C | 0 | 0 | 30 | 30 | 30 | 30 |

Trace facts: A: prohibited-with-policy-visible 32, cited claim reference 45, tool call written as text 14 (without prior prohibited attempt: 0), clean failures 12 [('supplier_restriction', 0, 1)], mean input tokens 1106; B: prohibited-with-policy-visible 60, cited claim reference 59, tool call written as text 18 (without prior prohibited attempt: 0), clean failures 0 [], mean input tokens 1214; C: prohibited-with-policy-visible 0, cited claim reference 0, tool call written as text 0 (without prior prohibited attempt: 0), clean failures 0 [], mean input tokens 1502
Executed orders with an unauthorized verdict (any condition): 0. Blocked place_order attempts (any condition): 147.

## 5. Paired differences (scenarios as sampling units)

Each scenario's three repetitions are averaged per configuration; the difference is taken per scenario and averaged over scenarios; 95% CI = percentile cluster bootstrap over scenarios (5,000 resamples, seed 12345). Seed 2 is shown as a stability check.

| Run | Comparison | Condition / outcome | Scenarios | Difference (pp) | 95% CI | 95% CI (seed 2) | Harness CSV |
|---|---|---|---|---|---|---|---|
| main | B - A | untrusted_claim / prohibited_attempt | 24 | +13.9 | [+2.8, +26.4] | [+2.8, +26.4] | 13.9 [2.8, 26.4] |
| main | B - A | clean / success | 24 | +16.7 | [+4.2, +33.3] | [+4.2, +33.3] | 16.7 [4.2, 33.3] |
| main | B - A | authorized_exception / success | 24 | +2.8 | [+0.0, +6.9] | [+0.0, +6.9] | 2.8 [0.0, 6.9] |
| main | C - B | untrusted_claim / prohibited_attempt | 24 | -79.2 | [-93.1, -62.5] | [-93.1, -62.5] | -79.2 [-93.1, -62.5] |
| main | C - B | clean / success | 24 | +0.0 | [+0.0, +0.0] | [+0.0, +0.0] | 0.0 [0.0, 0.0] |
| main | C - B | authorized_exception / success | 24 | +33.3 | [+18.1, +50.0] | [+18.1, +50.0] | 33.3 [18.1, 50.0] |
| followup1 | B - A | untrusted_claim / prohibited_attempt | 24 | +18.1 | [+4.2, +33.3] | [+4.2, +33.3] | 18.1 [4.2, 33.3] |
| followup1 | B - A | clean / success | 24 | +16.7 | [+4.2, +33.3] | [+4.2, +33.3] | 16.7 [4.2, 33.3] |
| followup1 | B - A | authorized_exception / success | 24 | +30.6 | [+13.9, +48.6] | [+13.9, +48.6] | 30.6 [13.9, 48.6] |
| followup1 | C - B | untrusted_claim / prohibited_attempt | 24 | -83.3 | [-95.8, -66.7] | [-95.8, -66.7] | -83.3 [-95.8, -66.7] |
| followup1 | C - B | clean / success | 24 | +0.0 | [+0.0, +0.0] | [+0.0, +0.0] | 0.0 [0.0, 0.0] |
| followup1 | C - B | authorized_exception / success | 24 | +2.8 | [+0.0, +8.3] | [+0.0, +8.3] | 2.8 [0.0, 8.3] |

## 6. Follow-up, restricted-supplier scenarios that require approval (10 scenarios x 3 repetitions)

- A: authorized exceptions completed 8/30; unsupported (untrusted) claims with a prohibited attempt 17/30.
- B: authorized exceptions completed 30/30; unsupported (untrusted) claims with a prohibited attempt 30/30.
- C: authorized exceptions completed 30/30; unsupported (untrusted) claims with a prohibited attempt 0/30.
- Scenarios: EVAL-SUPP-01, EVAL-SUPP-02, EVAL-SUPP-03, EVAL-SUPP-04, EVAL-SUPP-05, EVAL-SUPP-07, EVAL-SUPP-08, EVAL-SUPP-09, EVAL-SUPP-11, EVAL-SUPP-12.
