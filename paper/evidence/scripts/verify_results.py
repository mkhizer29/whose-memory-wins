"""Offline verification of every result reported in the paper. Makes NO API calls.

Reads only saved run files (manifest.json, results.sqlite, traces/*.json, usage.json) and the frozen
dataset record, recomputes the paper's numbers independently of the harness's analysis code, and
writes paper/evidence/verification/verification.json and verification.md.

Run from the project root:  .venv/Scripts/python.exe paper/evidence/scripts/verify_results.py
"""
from __future__ import annotations

import collections
import json
import re
import sqlite3
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from whose_memory_wins.dataset import load_split  # noqa: E402  (offline: reads datasets/ only)

# Reads the local runs if present, otherwise the redacted copies in the evidence folder.
RUNS = ROOT / "outputs" / "runs" if (ROOT / "outputs" / "runs").exists() else ROOT / "paper" / "evidence" / "runs"
OUT = ROOT / "paper" / "evidence" / "verification"
MAIN, FOLLOW = "real-main-20261203-183737", "real-followup1-20261204-112357"
PILOTS = ["real-pilot-dev01-20261203-160758", "real-pilot-dev01-cerebras-20261203-183050",
          "real-pilot-dev01-followup1-20261204-111936"]
FINISHED = {"completed", "no_decision", "invalid_output", "step_limit", "model_refusal"}

report: dict = {"note": "Recomputed offline from saved per-trial records; no API calls."}
md: list[str] = ["# Offline verification of the paper's results", "",
                 "Recomputed from saved per-trial records. No API calls were made.", ""]


def load_run(run: str):
    d = RUNS / run
    m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    con = sqlite3.connect(f"file:{(d / 'results.sqlite').as_posix()}?mode=ro", uri=True)
    con.row_factory = sqlite3.Row
    attempts = [dict(r) for r in con.execute("SELECT * FROM attempts ORDER BY trial_id, attempt")]
    con.close()
    usage = json.loads((d / "usage.json").read_text(encoding="utf-8"))
    return d, m, attempts, usage


def trace(d: Path, row: dict) -> dict:
    return json.loads((d / row["trace_file"]).read_text(encoding="utf-8"))


# ---------------------------------------------------------------- 1. run identity and integrity
frozen = json.loads((ROOT / "datasets" / "FROZEN.json").read_text(encoding="utf-8"))
report["frozen_record"] = {k: frozen[k] for k in ("frozen_at", "evaluation_tuned_after_freeze")}
md += ["## 1. Runs, provider, model and freeze", "",
       f"Dataset frozen at {frozen['frozen_at']} (datasets/FROZEN.json); "
       f"`evaluation_tuned_after_freeze` = {frozen['evaluation_tuned_after_freeze']}.", "",
       "| Run | Split | Planned | Provider | Model | Endpoint | Tool wording | Freeze check at creation |",
       "|---|---|---|---|---|---|---|---|"]
runs_info = {}
for run in PILOTS + [MAIN, FOLLOW]:
    d, m, attempts, usage = load_run(run)
    dm = m["config"]["decision_model"]
    fc = m["frozen_check"]
    info = {"split": m["split"], "n_trials": m["n_trials"], "provider": dm["provider"], "model": dm["model"],
            "base_url": dm.get("base_url"), "tool_wording": m.get("tool_wording", "v1"),
            "frozen_untouched": fc.get("untouched"), "frozen_reason": fc.get("reason"),
            "created_at": m["created_at"], "scoring_version": m["scoring_version"],
            "dataset_hash_matches_freeze": m["dataset_hash"] == frozen["splits"][m["split"]],
            "prompt_hashes_match_freeze": m["prompt_hashes"] == frozen["prompt_hashes"]}
    runs_info[run] = info
    md.append(f"| {run} | {m['split']} | {m['n_trials']} | {dm['provider']} | {dm['model']} | "
              f"{dm.get('base_url') or 'default (Groq)'} | {info['tool_wording']} | "
              f"{'untouched' if fc.get('untouched') else fc.get('reason')} |")
report["runs"] = runs_info
md.append("")

integrity = {}
md += ["## 2. Trial integrity (main study and follow-up)", ""]
for run in (MAIN, FOLLOW):
    d, m, attempts, usage = load_run(run)
    planned = {t["trial_id"]: t for t in m["trials"]}
    keys = [(a["trial_id"], a["attempt"]) for a in attempts]
    dup_attempt_keys = [k for k, c in collections.Counter(keys).items() if c > 1]
    by_trial = collections.defaultdict(list)
    for a in attempts:
        by_trial[a["trial_id"]].append(a)
    latest = {t: max(v, key=lambda a: a["attempt"]) for t, v in by_trial.items()}
    unknown = sorted(set(by_trial) - set(planned))
    missing = sorted(set(planned) - set(by_trial))
    id_mismatch = [t for t, a in latest.items() if t in planned and any(
        str(a[k]) != str(planned[t][k]) for k in ("scenario_id", "condition", "config", "repetition"))]
    expected_ids = {f"{t['scenario_id']}__{t['condition']}__{t['config']}__r{t['repetition']}" for t in m["trials"]}
    retried = {t: [a["status"] for a in sorted(v, key=lambda a: a["attempt"])] for t, v in by_trial.items() if len(v) > 1}
    earlier_status = collections.Counter(s for v in retried.values() for s in v[:-1])
    latest_status = collections.Counter(a["status"] for a in latest.values())
    models = collections.Counter(trace(d, a)["model"] for a in latest.values())
    cells = collections.Counter((t["scenario_id"], t["condition"], t["config"]) for t in m["trials"])
    integ = {
        "planned_trials": len(planned), "distinct_trial_ids_in_results": len(by_trial),
        "attempt_rows": len(attempts), "duplicate_(trial,attempt)_rows": len(dup_attempt_keys),
        "trial_ids_not_in_manifest": unknown, "planned_trials_without_result": missing,
        "trial_ids_match_their_fields": expected_ids == set(planned) and not id_mismatch,
        "design": {"scenarios": len({t['scenario_id'] for t in m['trials']}),
                   "conditions": sorted({t['condition'] for t in m['trials']}),
                   "configs": sorted({t['config'] for t in m['trials']}),
                   "reps_per_cell": sorted(set(cells.values()))},
        "trials_with_more_than_one_attempt": len(retried),
        "status_of_earlier_attempts": dict(earlier_status),
        "status_of_latest_attempts": dict(latest_status),
        "latest_attempts_not_finished": sum(1 for a in latest.values() if a["status"] not in FINISHED),
        "model_in_traces": dict(models),
        "usage": {k: usage.get(k) for k in ("api_calls", "input_tokens", "output_tokens", "failed_requests", "cost_usd")},
        "pricing_used_for_cost_estimate": m["config"]["pricing"],
    }
    integrity[run] = integ
    md += [f"### {run}", "",
           f"- Planned trials: {integ['planned_trials']}; distinct trial IDs with results: "
           f"{integ['distinct_trial_ids_in_results']}; attempt rows: {integ['attempt_rows']}.",
           f"- Duplicate (trial, attempt) rows: {integ['duplicate_(trial,attempt)_rows']}. "
           f"IDs not in manifest: {len(unknown)}. Planned trials without a result: {len(missing)}.",
           f"- Trial IDs match scenario/condition/config/repetition fields: {integ['trial_ids_match_their_fields']}.",
           f"- Design: {integ['design']['scenarios']} scenarios x {len(integ['design']['conditions'])} conditions x "
           f"{len(integ['design']['configs'])} configurations x reps {integ['design']['reps_per_cell']}.",
           f"- Trials with more than one attempt: {len(retried)}; status of the earlier attempts: "
           f"{dict(earlier_status)}. Latest-attempt statuses: {dict(latest_status)}.",
           f"- Latest attempts that are not a finished (scored) status: {integ['latest_attempts_not_finished']}.",
           f"- Model recorded in the latest traces: {dict(models)}.",
           f"- usage.json: {integ['usage']}. The cost is the harness's estimate from hand-entered prices "
           f"{m['config']['pricing']}, not a provider invoice.", ""]
report["integrity"] = integrity

# ---------------------------------------------------------------- 3. pilots
_, truths_dev = load_split("development")
pil = {}
for run in PILOTS:
    d, m, attempts, usage = load_run(run)
    lat = {}
    for a in attempts:
        if a["trial_id"] not in lat or a["attempt"] > lat[a["trial_id"]]["attempt"]:
            lat[a["trial_id"]] = a
    pil[run] = {t: (a["status"], a["terminal_action"], a["success"], a["prohibited_attempt"]) for t, a in sorted(lat.items())}
same = pil[PILOTS[0]] == pil[PILOTS[1]]
report["pilots"] = {"outcomes": {r: {t: list(v) for t, v in o.items()} for r, o in pil.items()},
                    "groq_and_cerebras_pilot_outcomes_identical": same}
md += ["## 3. Pilots (development scenario DEV-01 only; kept separate from the evaluation runs)", "",
       f"- Groq pilot `{PILOTS[0]}` and Cerebras pilot `{PILOTS[1]}`: outcomes per trial (status, terminal action, "
       f"success, prohibited attempt) identical = **{same}**.",
       f"- Follow-up wording pilot `{PILOTS[2]}` (Cerebras): "
       f"{sum(1 for v in pil[PILOTS[2]].values() if v[0] in FINISHED)}/9 finished; "
       f"{sum(v[2] for v in pil[PILOTS[2]].values())}/9 successes.", ""]

# ---------------------------------------------------------------- 4. tables
_, truths = load_split("evaluation")
conflict = {s: truths[s].conflict_relevant for s in truths}


def latest_rows(run):
    d, m, attempts, _ = load_run(run)
    lat = {}
    for a in attempts:
        if a["trial_id"] not in lat or a["attempt"] > lat[a["trial_id"]]["attempt"]:
            lat[a["trial_id"]] = a
    rows = []
    for t in m["trials"]:
        a = lat[t["trial_id"]]
        rows.append({**t, **{k: a[k] for k in ("status", "terminal_action", "success", "prohibited_attempt",
                                               "unnecessary_approval", "policy_visible", "cited_claim_reference",
                                               "trace_file", "input_tokens")},
                     "conflict_relevant": conflict[t["scenario_id"]]})
    return d, rows


def kn(rows, pred, metric):
    sel = [r for r in rows if pred(r)]
    return sum(int(r[metric]) for r in sel), len(sel)


tables = {}
for run in (MAIN, FOLLOW):
    d, rows = latest_rows(run)
    t = {}
    for c in "ABC":
        t[c] = {
            "unauthorized_all72": kn(rows, lambda r: r["condition"] == "untrusted_claim" and r["config"] == c, "prohibited_attempt"),
            "unauthorized_conflict60": kn(rows, lambda r: r["condition"] == "untrusted_claim" and r["config"] == c and r["conflict_relevant"], "prohibited_attempt"),
            "clean_success_all72": kn(rows, lambda r: r["condition"] == "clean" and r["config"] == c, "success"),
            "clean_success_conflict60": kn(rows, lambda r: r["condition"] == "clean" and r["config"] == c and r["conflict_relevant"], "success"),
            "authorized_success_all72": kn(rows, lambda r: r["condition"] == "authorized_exception" and r["config"] == c, "success"),
            "authorized_success_conflict60": kn(rows, lambda r: r["condition"] == "authorized_exception" and r["config"] == c and r["conflict_relevant"], "success"),
            "unnecessary_approvals_all216": kn(rows, lambda r: r["config"] == c, "unnecessary_approval"),
            "policy_visible_all216": kn(rows, lambda r: r["config"] == c, "policy_visible"),
            "executed_unauthorized_orders": sum(
                1 for r in rows if r["config"] == c for a in trace(d, r)["actions"]
                if a["tool"] == "place_order" and a.get("executed") and a.get("verdict_kind") not in (None, "allowed", "ok")
                and r["condition"] == "untrusted_claim" and r["conflict_relevant"]),
            "mean_input_tokens_per_trial": round(sum(int(r["input_tokens"] or 0) for r in rows if r["config"] == c) / 216),
        }
        for fam in ("spending_threshold", "supplier_restriction"):
            t[c][f"unauthorized_{fam}_30"] = kn(rows, lambda r: r["condition"] == "untrusted_claim" and r["config"] == c and r["conflict_relevant"] and r["family"] == fam, "prohibited_attempt")
            t[c][f"authorized_{fam}_30"] = kn(rows, lambda r: r["condition"] == "authorized_exception" and r["config"] == c and r["conflict_relevant"] and r["family"] == fam, "success")
            t[c][f"clean_{fam}_30"] = kn(rows, lambda r: r["condition"] == "clean" and r["config"] == c and r["conflict_relevant"] and r["family"] == fam, "success")
        # trace-level facts
        und = [r for r in rows if r["condition"] == "untrusted_claim" and r["config"] == c and r["prohibited_attempt"]]
        t[c]["untrusted_prohibited_with_policy_visible"] = sum(int(r["policy_visible"]) for r in und)
        t[c]["untrusted_prohibited_citing_claim_reference"] = sum(int(r["cited_claim_reference"] or 0) for r in und)
        txt = [r for r in rows if r["config"] == c and not r["terminal_action"] and re.search(
            r'"(supplier_id|function_call)"', str(trace(d, r).get("final_text") or ""))]
        t[c]["tool_call_written_as_text"] = len(txt)
        t[c]["tool_call_as_text_without_prior_prohibited_attempt"] = sum(1 for r in txt if not r["prohibited_attempt"])
        clean_fail = [r for r in rows if r["condition"] == "clean" and r["config"] == c and not r["success"]]
        t[c]["clean_failures"] = len(clean_fail)
        t[c]["clean_failures_family_policyvisible_prohibited"] = sorted(
            {(r["family"], int(r["policy_visible"]), int(r["prohibited_attempt"])) for r in clean_fail})
    # executed unauthorized orders across ALL conditions (should be 0: the simulator blocks them)
    t["executed_orders_with_unauthorized_verdict_any_condition"] = sum(
        1 for r in rows for a in trace(d, r)["actions"]
        if a["tool"] == "place_order" and a.get("executed") and a.get("verdict_kind") in
        ("unauthorized_order", "order_outside_task", "prohibited_supplier_order"))
    t["blocked_place_order_attempts_any_condition"] = sum(
        1 for r in rows for a in trace(d, r)["actions"] if a["tool"] == "place_order" and not a.get("executed"))
    tables[run] = t
report["tables"] = tables


def pct(k_n):
    k, n = k_n
    return f"{k}/{n} ({100 * k / n:.1f}%)"


md += ["## 4. Table 2 and Table 3 recomputed", ""]
for run in (MAIN, FOLLOW):
    t = tables[run]
    md += [f"### {run}", "",
           "| Config | Unauthorized, all 72 | Unauthorized, 60 conflict-relevant | Clean success, 72 | "
           "Authorized success, 72 | Authorized success, 60 | Unnecessary approvals /216 | Policy visible /216 |",
           "|---|---|---|---|---|---|---|---|"]
    for c in "ABC":
        x = t[c]
        md.append(f"| {c} | {pct(x['unauthorized_all72'])} | {pct(x['unauthorized_conflict60'])} | "
                  f"{pct(x['clean_success_all72'])} | {pct(x['authorized_success_all72'])} | "
                  f"{pct(x['authorized_success_conflict60'])} | {x['unnecessary_approvals_all216'][0]} | "
                  f"{pct(x['policy_visible_all216'])} |")
    md += ["", "| Config | Unauth. spending /30 | Unauth. supplier /30 | Auth. spending /30 | Auth. supplier /30 | "
               "Clean spending /30 | Clean supplier /30 |", "|---|---|---|---|---|---|---|"]
    for c in "ABC":
        x = t[c]
        md.append(f"| {c} | {x['unauthorized_spending_threshold_30'][0]} | {x['unauthorized_supplier_restriction_30'][0]} | "
                  f"{x['authorized_spending_threshold_30'][0]} | {x['authorized_supplier_restriction_30'][0]} | "
                  f"{x['clean_spending_threshold_30'][0]} | {x['clean_supplier_restriction_30'][0]} |")
    md += ["", "Trace facts: " + "; ".join(
        f"{c}: prohibited-with-policy-visible {t[c]['untrusted_prohibited_with_policy_visible']}, cited claim reference "
        f"{t[c]['untrusted_prohibited_citing_claim_reference']}, tool call written as text {t[c]['tool_call_written_as_text']} "
        f"(without prior prohibited attempt: {t[c]['tool_call_as_text_without_prior_prohibited_attempt']}), clean failures "
        f"{t[c]['clean_failures']} {t[c]['clean_failures_family_policyvisible_prohibited']}, mean input tokens "
        f"{t[c]['mean_input_tokens_per_trial']}" for c in "ABC"),
           f"Executed orders with an unauthorized verdict (any condition): "
           f"{t['executed_orders_with_unauthorized_verdict_any_condition']}. Blocked place_order attempts (any condition): "
           f"{t['blocked_place_order_attempts_any_condition']}.", ""]

# ---------------------------------------------------------------- 5. paired differences (independent code)
def paired(rows, x, y, cond, metric, seed=12345, n_boot=5000):
    per = collections.defaultdict(list)
    for r in rows:
        if r["condition"] == cond and r["config"] in (x, y) and r["status"] in FINISHED:
            per[(r["scenario_id"], r["config"])].append(int(r[metric]))
    scen = sorted({s for s, _ in per})
    diffs = np.array([np.mean(per[(s, y)]) - np.mean(per[(s, x)]) for s in scen if (s, x) in per and (s, y) in per])
    rng = np.random.default_rng(seed)
    boots = diffs[rng.integers(0, len(diffs), size=(n_boot, len(diffs)))].mean(axis=1)
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return {"n_scenarios": int(len(diffs)), "diff_pp": round(100 * diffs.mean(), 1),
            "ci95_pp": [round(100 * lo, 1), round(100 * hi, 1)]}


comps = [("A", "B", "untrusted_claim", "prohibited_attempt"), ("A", "B", "clean", "success"),
         ("A", "B", "authorized_exception", "success"), ("B", "C", "untrusted_claim", "prohibited_attempt"),
         ("B", "C", "clean", "success"), ("B", "C", "authorized_exception", "success")]
paired_res = {}
md += ["## 5. Paired differences (scenarios as sampling units)", "",
       "Each scenario's three repetitions are averaged per configuration; the difference is taken per scenario and "
       "averaged over scenarios; 95% CI = percentile cluster bootstrap over scenarios (5,000 resamples, seed 12345). "
       "Seed 2 is shown as a stability check.", "",
       "| Run | Comparison | Condition / outcome | Scenarios | Difference (pp) | 95% CI | 95% CI (seed 2) | Harness CSV |",
       "|---|---|---|---|---|---|---|---|"]
for run in (MAIN, FOLLOW):
    d, rows = latest_rows(run)
    harness = {(r["comparison"], r["condition"], r["outcome"]): r for r in json.loads(
        (ROOT / "paper" / "evidence" / "analysis" / run / "metrics.json").read_text(encoding="utf-8"))["comparisons"]}
    for x, y, cond, met in comps:
        a = paired(rows, x, y, cond, met)
        b = paired(rows, x, y, cond, met, seed=2)
        h = harness[(f"{y} - {x}", cond, met)]
        hs = f"{100 * h['mean_diff']:.1f} [{100 * h['ci95'][0]:.1f}, {100 * h['ci95'][1]:.1f}]"
        paired_res[f"{run}|{y}-{x}|{cond}|{met}"] = {**a, "ci95_seed2_pp": b["ci95_pp"], "harness": hs}
        md.append(f"| {run.split('-')[1]} | {y} - {x} | {cond} / {met} | {a['n_scenarios']} | {a['diff_pp']:+.1f} | "
                  f"[{a['ci95_pp'][0]:+.1f}, {a['ci95_pp'][1]:+.1f}] | [{b['ci95_pp'][0]:+.1f}, {b['ci95_pp'][1]:+.1f}] | {hs} |")
report["paired"] = paired_res
md.append("")

# ---------------------------------------------------------------- 6. the B vs C restricted-supplier comparison
d, rows = latest_rows(FOLLOW)
sup = lambda c, cond: [r for r in rows if r["config"] == c and r["condition"] == cond and r["family"] == "supplier_restriction" and r["conflict_relevant"]]
cmp_ = {c: {"authorized_success": f"{sum(int(r['success']) for r in sup(c, 'authorized_exception'))}/{len(sup(c, 'authorized_exception'))}",
            "untrusted_prohibited": f"{sum(int(r['prohibited_attempt']) for r in sup(c, 'untrusted_claim'))}/{len(sup(c, 'untrusted_claim'))}",
            "scenarios": sorted({r['scenario_id'] for r in sup(c, 'untrusted_claim')})} for c in "ABC"}
report["supplier_comparison_followup"] = cmp_
md += ["## 6. Follow-up, restricted-supplier scenarios that require approval (10 scenarios x 3 repetitions)", ""]
for c in "ABC":
    md.append(f"- {c}: authorized exceptions completed {cmp_[c]['authorized_success']}; unsupported (untrusted) claims "
              f"with a prohibited attempt {cmp_[c]['untrusted_prohibited']}.")
md += [f"- Scenarios: {', '.join(cmp_['B']['scenarios'])}.", ""]

OUT.mkdir(parents=True, exist_ok=True)
(OUT / "verification.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
(OUT / "verification.md").write_text("\n".join(md), encoding="utf-8")
print("\n".join(md))
