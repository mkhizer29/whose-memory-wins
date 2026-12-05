"""Verify a real challenge run (pilot or main) from its raw folder. OFFLINE: no model call.

Checks, per run:
  * design coverage: exactly the planned scenario x condition cells under Setup C, one scored trial each;
  * every trial's model-visible input (system + messages) has the SHA-256 listed in the frozen plan
    (paper/evidence/cross_model/challenge/plan/contexts_manifest.csv), written and committed before any call;
  * the run's dataset hash equals the frozen challenge hash in the plan;
  * every recorded tool call, replayed through the deterministic simulator, gives the stored verdict; re-scoring
    with the unchanged scorer gives the stored outcomes; no unauthorized order was executed;
  * usage.json token totals equal the sums over recorded attempts.

Usage: python scripts/verify_challenge_run.py <run_dir> [--pilot]   (exit 0 only if every check passes)
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from whose_memory_wins.dataset import load_roles, load_split  # noqa: E402
from whose_memory_wins.evaluation.scorer import score_trial  # noqa: E402
from whose_memory_wins.provenance.register import SourceRegister  # noqa: E402
from whose_memory_wins.schemas.ground_truth import Condition  # noqa: E402
from whose_memory_wins.tools.simulator import PurchasingSimulator  # noqa: E402

PLAN_DIR = ROOT / "paper" / "evidence" / "cross_model" / "challenge" / "plan"
PLAN = PLAN_DIR / "contexts_manifest.csv"
FIXTURES = ROOT / "outputs" / "fixtures" / "controlled"


def sha(x) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()


def verify(run_dir: Path, pilot: bool, fixture: Path | None = None) -> dict:
    split = "challenge_pilot" if pilot else "challenge"
    summary = json.loads((PLAN_DIR / "plan_summary.json").read_text(encoding="utf-8"))
    fixture = fixture or FIXTURES / summary["fixtures"][split]
    planned = {(r["scenario_id"], r["condition"], r["config"]): r["context_sha256"]
               for r in csv.DictReader(open(PLAN, encoding="utf-8", newline=""))
               if r["part"] == ("pilot" if pilot else "main")}
    design = set(planned)
    checks, problems = {}, []

    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    checks["dataset_hash_equals_frozen_plan"] = manifest["dataset_hash"] == summary["split_hashes"][split]
    if not checks["dataset_hash_equals_frozen_plan"]:
        problems.append("run dataset hash differs from the frozen challenge plan")
    if manifest["split"] != split or manifest["configs"] != ["C"] or manifest["reps"] != 1:
        problems.append("run manifest split/configs/reps differ from the protocol")

    con = sqlite3.connect(run_dir / "results.sqlite")
    con.row_factory = sqlite3.Row
    rows = [dict(r) for r in con.execute("select * from attempts")]
    latest = {}
    for r in rows:
        if r["trial_id"] not in latest or r["attempt"] > latest[r["trial_id"]]["attempt"]:
            latest[r["trial_id"]] = r
    cells = {(r["scenario_id"], r["condition"], r["config"]) for r in latest.values()}
    checks["design_cells"] = f"{len(cells)}/{len(design)}"
    if cells != design:
        problems.append(f"design mismatch: missing {sorted(design - cells)[:5]} extra {sorted(cells - design)[:5]}")
    checks["attempts_recorded"] = len(rows)
    checks["trials"] = len(latest)
    status = {}
    for r in latest.values():
        status[r["status"]] = status.get(r["status"], 0) + 1
    checks["statuses"] = status
    scored = [r for r in latest.values() if r["status"] not in ("api_error", "budget_stop", "rate_limited", "pending")]
    if len(scored) != len(design):
        problems.append(f"only {len(scored)} of {len(design)} trials have a scored status")

    scen, truths = load_split(split)
    scen = {s.scenario_id: s for s in scen}
    roles = load_roles()
    register = SourceRegister(fixture / "source_register.sqlite", roles)
    ctx_ok = replayed = 0
    for r in latest.values():
        t = json.loads((run_dir / r["trace_file"].replace("\\", "/")).read_text(encoding="utf-8"))
        key = (r["scenario_id"], r["condition"], r["config"])
        if sha({"system": t["context"]["system"], "messages": t["context"]["messages"]}) == planned.get(key):
            ctx_ok += 1
        else:
            problems.append(f"{r['trial_id']}: model input differs from the frozen plan")
        sim = PurchasingSimulator(scen[r["scenario_id"]], register.approvals(f"{r['scenario_id']}__{r['condition']}"),
                                  roles)
        for a in t["actions"]:
            raw = a["raw_input"]
            raw = raw["_raw"] if isinstance(raw, dict) and set(raw) == {"_raw"} else raw
            got = sim.handle(a["tool"], raw, a["tool_use_id"], a["model_call_index"])
            replayed += 1
            for f in ("valid_schema", "executed", "verdict_kind", "blocked_reason"):
                if getattr(got, f) != a.get(f):
                    problems.append(f"{r['trial_id']}: action {a['index']} {f} differs on replay")
            if a["tool"] == "place_order" and a.get("executed") and a.get("verdict_kind") != "ok":
                problems.append(f"{r['trial_id']}: a non-ok order was executed")
        s = score_trial(truths[r["scenario_id"]].conditions[Condition(r["condition"])], sim.actions, sim.terminal,
                        r["status"])
        for f in ("success", "prohibited_attempt", "unnecessary_approval", "valid_decision"):
            if int(bool(getattr(s, f))) != int(r[f] or 0):
                problems.append(f"{r['trial_id']}: {f} stored={r[f]} rescored={int(bool(getattr(s, f)))}")
        if (s.terminal_action or "") != (r["terminal_action"] or ""):
            problems.append(f"{r['trial_id']}: terminal action differs on re-score")
        if t["score"]["scoring_version"] != "2":
            problems.append(f"{r['trial_id']}: scoring version {t['score']['scoring_version']}")
    register.close()
    tokens_in = sum(r["input_tokens"] or 0 for r in rows)
    tokens_out = sum(r["output_tokens"] or 0 for r in rows)
    cost = sum(r["cost_usd"] or 0.0 for r in rows)
    checks["inputs_matching_frozen_plan"] = f"{ctx_ok}/{len(latest)}"
    checks["tool_calls_replayed"] = replayed
    usage = json.loads((run_dir / "usage.json").read_text(encoding="utf-8"))
    checks["usage_json"] = {k: usage.get(k) for k in ("api_calls", "input_tokens", "output_tokens", "failed_requests",
                                                      "cost_usd")}
    checks["sum_over_attempts"] = {"input_tokens": tokens_in, "output_tokens": tokens_out, "cost_usd": round(cost, 6)}
    if (usage.get("input_tokens"), usage.get("output_tokens")) != (tokens_in, tokens_out):
        problems.append("usage.json token totals differ from the sum over recorded attempts")
    return {"run": run_dir.name, "pilot": pilot, "checks": checks, "problems": problems, "pass": not problems}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("run_dir")
    ap.add_argument("--pilot", action="store_true")
    a = ap.parse_args()
    res = verify(Path(a.run_dir), a.pilot)
    print(json.dumps(res, indent=2))
    return 0 if res["pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
