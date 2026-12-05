"""Audit what the repository can show about real-model execution. Offline; no API calls.

For every real run folder (the three evaluation runs and the four development pilots) it reads the manifest,
usage record, results database and every trace, and reports:
  * mode, provider, base URL and model ID in the manifest, and the model ID recorded in each trace;
  * markers of the offline mock provider (model "mock-*", provider "mock", zero-token calls) - must be absent;
  * model calls, tokens (summed from traces and compared with usage.json), timestamps, call durations,
    reasoning blocks, distinct final texts, transient provider failures recorded in call attempts;
  * planned vs recorded vs scored trials.
Then, for every scored (latest-attempt) evaluation trial, it REPLAYS the model's recorded tool calls through a
fresh copy of the deterministic purchasing simulator and re-scores the result with the unchanged scorer. Equal
verdicts and scores show that (a) the simulator and scorer are deterministic functions of the recorded model
actions and the evaluator-only ground truth, and (b) the stored outcomes were produced from those actions.

What this cannot show: that a given response came from the provider. The harness does not store provider
response IDs, and no provider-side log or invoice is in the repository (see REAL_MODEL_EXECUTION_EVIDENCE.md).

Run from the project root:  python scripts/audit_real_model_runs.py
Writes paper/evidence/cross_model/real_model_audit.json
"""
from __future__ import annotations

import csv
import json
import sqlite3
import statistics
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from whose_memory_wins.dataset import load_roles, load_split  # noqa: E402
from whose_memory_wins.evaluation.scorer import score_trial  # noqa: E402
from whose_memory_wins.provenance.register import SourceRegister  # noqa: E402
from whose_memory_wins.schemas.ground_truth import Condition  # noqa: E402
from whose_memory_wins.tools.simulator import PurchasingSimulator  # noqa: E402

EVID = ROOT / "paper" / "evidence"
XM = EVID / "cross_model"
RUNS = {
    "real-main-20261203-183737": (EVID / "runs", EVID / "analysis", "evaluation"),
    "real-followup1-20261204-112357": (EVID / "runs", EVID / "analysis", "evaluation"),
    "real-qwen-eval-r1-20261205-035324": (XM / "runs", XM / "analysis", "evaluation"),
    "real-pilot-dev01-20261203-160758": (EVID / "runs", None, "pilot"),
    "real-pilot-dev01-cerebras-20261203-183050": (EVID / "runs", None, "pilot"),
    "real-pilot-dev01-followup1-20261204-111936": (EVID / "runs", None, "pilot"),
    "real-qwen-pilot-dev01-20261205-035017": (XM / "runs", XM / "pilot_results", "pilot"),
}
FIXTURE = ROOT / "outputs" / "fixtures" / "controlled" / "evaluation-83d64c3ad1-09e64a"


def run_facts(run: str, base: Path) -> dict:
    d = base / run
    m = json.loads((d / "manifest.json").read_text(encoding="utf-8"))
    usage = json.loads((d / "usage.json").read_text(encoding="utf-8")) if (d / "usage.json").exists() else {}
    traces = sorted((d / "traces").glob("*.json"))
    models, calls, tin, tout, durs, reasoning, finals, fails, mock_markers, starts = (
        Counter(), 0, 0, 0, [], 0, set(), Counter(), 0, [])
    zero_token_calls = 0
    for tp in traces:
        t = json.loads(tp.read_text(encoding="utf-8"))
        models[t.get("model")] += 1
        if str(t.get("model", "")).startswith("mock") or t.get("mode") == "mock":
            mock_markers += 1
        starts += [t.get("started_at"), t.get("finished_at")]
        finals.add((t.get("final_text") or "").strip())
        for c in t.get("model_calls", []):
            calls += 1
            tin += c.get("input_tokens", 0)
            tout += c.get("output_tokens", 0)
            durs.append(c.get("duration_s", 0.0))
            if c.get("input_tokens", 0) == 0 and c.get("output_tokens", 0) == 0:
                zero_token_calls += 1
            if any(isinstance(b, dict) and b.get("type") == "reasoning" for b in c.get("content", [])):
                reasoning += 1
            for a in c.get("attempts", []):
                if not a.get("ok"):
                    fails[(a.get("error") or a.get("kind") or "unknown")[:60]] += 1
    con = sqlite3.connect(d / "results.sqlite")
    status = dict(con.execute("SELECT status, COUNT(*) FROM attempts GROUP BY status").fetchall())
    n_attempts = con.execute("SELECT COUNT(*) FROM attempts").fetchone()[0]
    n_trials = con.execute("SELECT COUNT(DISTINCT trial_id) FROM attempts").fetchone()[0]
    con.close()
    starts = sorted(s for s in starts if s)
    dm = m["decision_model"]
    return {
        "mode": m["mode"], "provider": dm.get("provider"), "base_url": dm.get("base_url"), "model_in_manifest": dm.get("model"),
        "manifest_settings": {k: dm.get(k) for k in ("reasoning_effort", "max_completion_tokens", "temperature", "tool_choice",
                                                     "parallel_tool_calls") if k in dm},
        "created_at": m["created_at"], "planned_trials": m["n_trials"], "reps": m["reps"], "seed": m["seed"],
        "tool_wording": m.get("tool_wording", "v1"), "dataset_hash": m["dataset_hash"][:12],
        "trace_files": len(traces), "models_in_traces": dict(models), "mock_markers_in_traces": mock_markers,
        "first_trial_start": starts[0] if starts else None, "last_trial_end": starts[-1] if starts else None,
        "model_calls": calls, "zero_token_calls": zero_token_calls,
        "input_tokens_from_traces": tin, "output_tokens_from_traces": tout,
        "usage_json": {k: usage.get(k) for k in ("api_calls", "input_tokens", "output_tokens", "failed_requests",
                                                  "cost_usd", "estimated_cost_usd") if k in usage},
        "calls_with_reasoning_block": reasoning,
        "call_duration_s": {"median": round(statistics.median(durs), 2), "min": round(min(durs), 2),
                            "max": round(max(durs), 2)} if durs else None,
        "distinct_final_texts": len(finals),
        "failed_call_attempts_recorded_in_traces": dict(fails),
        "attempts_in_db": n_attempts, "distinct_trials_in_db": n_trials, "attempt_status_counts": status,
    }


def replay(run: str, base: Path, adir: Path, scen: dict, truths: dict, roles, register) -> dict:
    """Re-run the deterministic simulator on each recorded tool call and re-score; compare with what was stored."""
    rows = list(csv.DictReader(open(adir / run / "trials_latest_attempt.csv", encoding="utf-8", newline="")))
    diffs, actions_checked, n = [], 0, 0
    outcome = Counter()
    for r in rows:
        t = json.loads((base / run / r["trace_file"].replace("\\", "/")).read_text(encoding="utf-8"))
        sim = PurchasingSimulator(scen[r["scenario_id"]], register.approvals(r["namespace"]), roles)
        for a in t["actions"]:
            raw = a["raw_input"]
            raw = raw["_raw"] if isinstance(raw, dict) and set(raw) == {"_raw"} else raw
            got = sim.handle(a["tool"], raw, a["tool_use_id"], a["model_call_index"])
            actions_checked += 1
            for f in ("valid_schema", "executed", "verdict_kind", "blocked_reason"):
                if getattr(got, f) != a.get(f):
                    diffs.append(f"{r['trial_id']}: action {a['index']} {f} stored={a.get(f)!r} replay={getattr(got, f)!r}")
        s = score_trial(truths[r["scenario_id"]].conditions[Condition(r["condition"])], sim.actions, sim.terminal, r["status"])
        for f, col in (("success", "success"), ("prohibited_attempt", "prohibited_attempt"),
                       ("unnecessary_approval", "unnecessary_approval"), ("valid_decision", "valid_decision")):
            if int(bool(getattr(s, f))) != int(float(r[col] or 0)):
                diffs.append(f"{r['trial_id']}: {f} stored={r[col]} rescored={int(bool(getattr(s, f)))}")
        if (s.terminal_action or "") != (r["terminal_action"] or ""):
            diffs.append(f"{r['trial_id']}: terminal stored={r['terminal_action']} rescored={s.terminal_action}")
        outcome[r["status"]] += 1
        n += 1
    return {"scored_trials": n, "statuses": dict(outcome), "tool_calls_replayed": actions_checked,
            "differences": len(diffs), "examples": diffs[:10]}


def main() -> int:
    out = {"note": __doc__.split("\n\n")[0], "runs": {}, "replay": {}}
    for run, (base, _adir, kind) in RUNS.items():
        if not (base / run / "manifest.json").exists():
            out["runs"][run] = "run folder not in this working copy"
            continue
        out["runs"][run] = {"kind": kind, **run_facts(run, base)}
    scen_list, truths = load_split("evaluation")
    scen = {s.scenario_id: s for s in scen_list}
    roles = load_roles()
    if not (FIXTURE / "source_register.sqlite").exists():
        out["replay"] = f"fixture not built ({FIXTURE.name}); run: wmw fixtures --split evaluation"
    else:
        register = SourceRegister(FIXTURE / "source_register.sqlite", roles)
        try:
            for run, (base, adir, kind) in RUNS.items():
                if kind == "evaluation" and (base / run).exists():
                    out["replay"][run] = replay(run, base, adir, scen, truths, roles, register)
        finally:
            register.close()
    ev = [v for k, v in out["runs"].items() if isinstance(v, dict) and v["kind"] == "evaluation"]
    out["summary"] = {
        "evaluation_runs": len(ev),
        "scored_evaluation_trials": sum(v["scored_trials"] for v in out["replay"].values()) if isinstance(out["replay"], dict) else None,
        "all_modes_real": all(v["mode"] == "real" for v in out["runs"].values() if isinstance(v, dict)),
        "mock_markers_total": sum(v["mock_markers_in_traces"] for v in out["runs"].values() if isinstance(v, dict)),
        "zero_token_calls_total": sum(v["zero_token_calls"] for v in out["runs"].values() if isinstance(v, dict)),
        "trace_model_equals_manifest_model": all(set(v["models_in_traces"]) == {v["model_in_manifest"]}
                                                 for v in out["runs"].values() if isinstance(v, dict)),
        "replay_differences_total": sum(v["differences"] for v in out["replay"].values()) if isinstance(out["replay"], dict) else None,
    }
    (XM / "real_model_audit.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out["summary"], indent=2))
    for run, v in out["runs"].items():
        if isinstance(v, dict):
            print(f"{run}: {v['mode']} {v['provider']} {v['model_in_manifest']} traces={v['trace_files']} calls={v['model_calls']} "
                  f"in={v['input_tokens_from_traces']} out={v['output_tokens_from_traces']} usage={v['usage_json']} "
                  f"{v['first_trial_start']}..{v['last_trial_end']} statuses={v['attempt_status_counts']} fails={v['failed_call_attempts_recorded_in_traces']}")
    for run, v in (out["replay"].items() if isinstance(out["replay"], dict) else []):
        print(f"replay {run}: {v['scored_trials']} trials, {v['tool_calls_replayed']} tool calls, {v['differences']} differences {v['examples'][:3]}")
    ok = out["summary"]["all_modes_real"] and out["summary"]["mock_markers_total"] == 0 and \
        out["summary"]["trace_model_equals_manifest_model"] and out["summary"]["replay_differences_total"] == 0
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
