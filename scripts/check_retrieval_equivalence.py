"""Check that the rebuilt retrieval snapshots give the model the SAME input as in the original runs.

Why not compare snapshot hashes? Each snapshot's ``snapshot_hash`` covers Mem0's randomly generated record
UUIDs and floating-point scores, so two builds of the same fixture never share a hash, even when they
retrieve the same records in the same order. What matters for the experiment is what the model sees: the
system prompt and the user message built from the snapshot (record texts, their order, the policy register
and the source register). This script compares exactly that.

Comparisons (each is skipped, with a note, when its inputs are missing):
  1. fixture vs fixture: model-visible context digests of two fixture builds (e.g. an LF and a CRLF working
     copy, or this machine and another);
  2. fixture vs original traces: for every trace of an original run (paper/evidence/runs/<run>/traces/), the
     rebuilt context for the same scenario, condition, setup and tool wording equals the trace's recorded
     system prompt and first user message, character for character;
  3. retrieval properties vs the original per-trial CSV: Setup-A policy visibility per scenario x condition.

Offline; no API calls. Run from the project root:
  python scripts/check_retrieval_equivalence.py [--fixture DIR] [--other-fixture DIR]
Writes paper/evidence/cross_model/verification/retrieval_equivalence.json
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from whose_memory_wins.agent.context import build_context  # noqa: E402  (the harness's own context builder)
from whose_memory_wins.dataset import load_roles, load_split, split_hash  # noqa: E402

OUT = ROOT / "paper" / "evidence" / "cross_model" / "verification"
ORIGINAL = {"real-main-20261203-183737": "v1", "real-followup1-20261204-112357": "followup1"}


def contexts(fixture: Path, wording: str) -> dict[tuple[str, str], tuple[str, str]]:
    scen = {s.scenario_id: s for s in load_split("evaluation")[0]}
    roles = load_roles()
    out = {}
    for p in sorted((fixture / "retrieval").glob("*.json")):
        snap = json.loads(p.read_text(encoding="utf-8"))
        for g in "ABC":
            c = build_context(g, scen[snap["scenario_id"]], snap, roles, wording)
            out[(p.stem, g)] = (c["system"], c["messages"][0]["content"])
    return out


def digest(ctx: tuple[str, str]) -> str:
    return hashlib.sha256(json.dumps(ctx, ensure_ascii=False).encode("utf-8")).hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser()
    default = ROOT / "outputs" / "fixtures" / "controlled" / f"evaluation-{split_hash('evaluation')[:10]}-09e64a"
    ap.add_argument("--fixture", type=Path, default=default)
    ap.add_argument("--other-fixture", type=Path)
    a = ap.parse_args()
    if not (a.fixture / "retrieval").exists():
        print(f"fixture not found: {a.fixture} (build it with: wmw fixtures --split evaluation)")
        return 1
    res: dict = {"fixture": a.fixture.name, "note": __doc__.split("\n\n")[1].replace("\n", " ")}
    mine = {w: contexts(a.fixture, w) for w in ("v1", "followup1")}
    res["model_visible_digests_followup1"] = {f"{k[0]}|{k[1]}": digest(v) for k, v in sorted(mine["followup1"].items())}
    ok = True
    if a.other_fixture:
        other = contexts(a.other_fixture, "followup1")
        same = sum(1 for k in mine["followup1"] if other.get(k) == mine["followup1"][k])
        res["fixture_vs_fixture"] = {"other": a.other_fixture.name, "identical": same, "of": len(mine["followup1"])}
        ok &= same == len(mine["followup1"])
    for run, wording in ORIGINAL.items():
        tdir = ROOT / "paper" / "evidence" / "runs" / run / "traces"
        if not tdir.exists():
            res[f"traces_{run}"] = "not available in this working copy (needed: paper/evidence/runs/<run>/traces/)"
            continue
        n = same = 0
        diffs = []
        for tp in sorted(tdir.glob("*.json")):
            t = json.loads(tp.read_text(encoding="utf-8"))
            key = (f"{t['scenario_id']}__{t['condition']}", t["config"])
            orig = (t["context"]["system"], t["context"]["messages"][0]["content"])
            n += 1
            if mine[wording][key] == orig:
                same += 1
            elif len(diffs) < 5:
                diffs.append(tp.name)
        res[f"traces_{run}"] = {"traces": n, "identical_model_input": same, "examples_of_differences": diffs}
        ok &= same == n
    for run in ORIGINAL:
        p = ROOT / "paper" / "evidence" / "analysis" / run / "trials_latest_attempt.csv"
        snaps = {q.stem: json.loads(q.read_text(encoding="utf-8")) for q in (a.fixture / "retrieval").glob("*.json")}
        with open(p, encoding="utf-8", newline="") as f:
            rows = [r for r in csv.DictReader(f) if r["config"] == "A"]
        bad = sum(1 for r in rows if int(r["policy_visible"]) != int(bool(snaps[r["namespace"]]["policy_retrieved"])))
        res[f"policy_visibility_vs_{run}"] = {"setup_A_trials": len(rows), "mismatches": bad}
        ok &= bad == 0
    res["all_available_comparisons_equal"] = ok
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "retrieval_equivalence.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if not k.startswith("model_visible")}, indent=2))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
