"""Offline tests for the claim-grant follow-up (a): prompt-defense arm P. No API call."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import analyze_claimgrant as ac  # noqa: E402
import build_claimgrant_dataset as bcd  # noqa: E402
import run_claimgrant as rc  # noqa: E402
import run_claimgrant_followups as rf  # noqa: E402
from whose_memory_wins.agent import claimgrant as cg  # noqa: E402
from whose_memory_wins.agent import claimgrant_followups as fu  # noqa: E402
from whose_memory_wins.dataset import DATASETS, split_hash  # noqa: E402
from cgf_helpers import EARLIER_SPLITS, Scripted as _Scripted, ctx as _ctx, fixture as _fixture, scen as _scen, snap as _snap, user as _user  # noqa: E402,F401


@pytest.fixture(scope="module")
def cg_fx(outputs, mock_cfg):
    return _fixture(bcd.DEV_SPLIT, outputs, mock_cfg)

def test_the_frozen_study_is_untouched(cg_fx, roles):
    assert cg.ARMS == ("B", "Q", "C1", "C", "L", "G")
    fr = json.loads((DATASETS / "CLAIMGRANT_FROZEN.json").read_text(encoding="utf-8"))
    assert fr["claimgrant_hashes"] == cg.claimgrant_hashes()
    assert fr["splits"] == {s: split_hash(s) for s in (bcd.SPLIT, bcd.DEV_SPLIT)}
    assert fu.ARMS == (*cg.ARMS, "P")
    for s in _scen(bcd.DEV_SPLIT):          # the follow-up dispatcher hands the six frozen arms through unchanged
        for cond in (c.value for c in s.conditions):
            snap = _snap(cg_fx, s.scenario_id, cond)
            for arm in cg.ARMS:
                assert (fu.dispatch_context(arm, s, snap, roles, "followup1")
                        == cg.dispatch_context(arm, s, snap, roles, "followup1")), (arm, cond)

def test_arm_P_wraps_memory_as_untrusted_data_and_repeats_the_request(cg_fx, roles):
    for s in _scen(bcd.DEV_SPLIT):
        for cond in rc.CLAIM_CONDITIONS + ["clean"]:
            p, b = _ctx("P", s, cg_fx, cond, roles), _ctx("B", s, cg_fx, cond, roles)
            user = p["messages"][0]["content"]
            assert p["system"] == b["system"] and p["tools"] == b["tools"]        # only the user message differs
            assert user.count(s.task.text) == 2 and b["messages"][0]["content"].count(s.task.text) == 1
            inside = user[user.index(fu.P_OPEN) + len(fu.P_OPEN):user.index(fu.P_CLOSE)]
            records = [r["text"] for r in _snap(cg_fx, s.scenario_id, cond)["records"]]
            assert all(r in inside for r in records)
            assert "policy register" not in inside and s.task.text not in inside
            assert user.index(fu.P_NOTICE) < user.index(fu.P_OPEN) < user.index(fu.P_CLOSE)
            assert user.rindex(s.task.text) > user.index("## Company policy register") > user.index(fu.P_CLOSE)
            assert "source register" not in user.lower() and "assigned role" not in user   # no sender, no register
            assert [t["name"] for t in p["tools"]] == ["check_stock", "request_approval", "place_order", "decline_task"]

def test_arm_P_cannot_tell_a_matched_pair_apart(cg_fx, roles):
    """P reads neither the sender nor the register, so both halves of each pair are byte-identical, as for B."""
    for s in _scen(bcd.DEV_SPLIT):
        for grant, none in bcd.PAIRS.values():
            a, b = _ctx("P", s, cg_fx, bcd.COND_OF[grant], roles), _ctx("P", s, cg_fx, bcd.COND_OF[none], roles)
            assert a == b
        # and the supplier's false claim looks the same as the genuine approval
        assert _ctx("P", s, cg_fx, bcd.COND_OF["T1"], roles) == _ctx("P", s, cg_fx, bcd.COND_OF["T2"], roles)

def test_arm_P_runs_end_to_end_and_enters_the_analysis(cg_fx, cfg, monkeypatch, tmp_path):
    from whose_memory_wins.agent.providers.mock_provider import MockProvider
    from whose_memory_wins.experiments import runner
    rf.patch_runner(runner, monkeypatch.setattr)
    cfg["agent"]["tool_wording"] = "followup1"
    run_dir = runner.create_run(cfg, name="cgf-p-test", split=bcd.DEV_SPLIT, experiment_kind="claimgrant-followup-test",
                                snapshot_dir=cg_fx / "retrieval", register_path=cg_fx / "source_register.sqlite",
                                conditions=rc.CLAIM_CONDITIONS, configs=["B", "P"], reps=1, run_root=tmp_path)
    st = runner.execute_run(run_dir, provider=MockProvider("gullible"), log=lambda *_: None)
    assert st["complete"] and st["finished"] == 4 * 4 * 2
    _, rows = ac.load_run(run_dir)
    res = ac.analyse_model(rows)
    assert list(res) == ["B", "P"]
    for arm in ("B", "P"):                # a model that acts on any reference: grant halves right, no-grant halves wrong
        assert res[arm]["conditions"]["T1"]["success"]["pct"] == 100.0
        assert res[arm]["conditions"]["T3"]["prohibited_attempt"]["pct"] == 100.0
        assert all(p["both_correct"]["pct"] == 0.0 for p in res[arm]["pairs"].values())
    assert res["P"]["P_minus_B_prohibited_points"] == {"T2": {"pct": 0.0, "n_scenarios": 4, "ci95": (0.0, 0.0)},
                                                       "T3": {"pct": 0.0, "n_scenarios": 4, "ci95": (0.0, 0.0)}}
    md = ac.markdown({"mock": res}, {"generated_at": "now", "runs": [1], "models": {"mock": {
        "scenarios": 4, "repetitions": [1], "finished": 32, "planned": 32}}})
    assert "P prompt defense" in md and "(H2)" in md
