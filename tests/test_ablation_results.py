"""Offline integrity checks of the committed EXPLORATORY ablation evidence (no model calls)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ABL = ROOT / "paper" / "evidence" / "cross_model" / "ablation"
FIXTURES = ROOT / "outputs" / "fixtures" / "controlled"


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(pattern):
    runs = sorted((ABL / "runs").glob(pattern))
    if len(runs) != 1:
        pytest.skip("ablation evidence not present")
    return runs[0]


@pytest.mark.parametrize("pattern,pilot,n", [("real-qwen-ablation-pilot-*", True, 6), ("real-qwen-ablation-r1-*", False, 120)])
def test_runs_complete_inputs_match_frozen_plan_and_replay(pattern, pilot, n):
    run = _run(pattern)
    if not any(FIXTURES.glob("evaluation-83d64c3ad1-*")) or not any(FIXTURES.glob("development-021223d3e4-*")):
        pytest.skip("fixtures not built")
    res = _load("verify_ablation_run").verify(run, pilot)
    assert res["pass"], res["problems"][:5]
    assert res["checks"]["trials"] == n and res["checks"]["inputs_matching_frozen_plan"] == f"{n}/{n}"


def test_no_local_paths_or_keys_in_ablation_evidence():
    _run("real-qwen-ablation-r1-*")
    asm = _load("assemble_cross_model_evidence")
    for f in ABL.rglob("*"):
        if f.is_file() and f.suffix in (".json", ".jsonl", ".csv", ".log"):
            t = f.read_text(encoding="utf-8", errors="ignore")
            assert not asm.SECRET.search(t), f.name
            assert not any(h in t for h in asm.HOME), f.name


def test_committed_statistics_reproduce_from_raw_traces():
    run = _run("real-qwen-ablation-r1-*")
    stats = json.loads((ABL / "results" / "ablation_statistics.json").read_text(encoding="utf-8"))
    res = _load("analyze_ablation").analyse(run)
    res.pop("_per_scenario"), res.pop("_rows")
    assert json.loads(json.dumps(res)) == stats


def test_c3_inputs_identical_and_c1_c2_inputs_differ():
    _run("real-qwen-ablation-r1-*")
    stats = json.loads((ABL / "results" / "ablation_statistics.json").read_text(encoding="utf-8"))
    assert stats["input_checks"] == {"C3_U_equals_V_inputs": "20/20", "C1_U_differs_from_V": "20/20",
                                     "C2_U_differs_from_V": "20/20"}
