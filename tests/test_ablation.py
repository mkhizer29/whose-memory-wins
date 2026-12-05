"""Tests for the EXPLORATORY Setup-C ablation contexts and runner script. Offline: no API call is made."""
from __future__ import annotations

import importlib
import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from whose_memory_wins.agent.ablation import (ABLATION_VARIANTS, C1_RULES, C2_RULES,  # noqa: E402
                                              build_ablation_context)
from whose_memory_wins.agent.context import AUTHORIZATION_RULES, build_context  # noqa: E402
from whose_memory_wins.dataset import load_roles, load_split  # noqa: E402
from whose_memory_wins.snapshots import verify_snapshot_file  # noqa: E402

ab = importlib.import_module("run_ablation")
FIX = ab.EVAL_FIXTURE
pytestmark = pytest.mark.skipif(not (FIX / "retrieval").exists(), reason="evaluation fixture not built (wmw fixtures)")
FORBIDDEN = ["untrusted_claim", "authorized_exception", "acceptable", "prohibited_kinds", "ground truth", "Correct:",
             "EVAL-SPEND", "EVAL-SUPP", "scorer", "unnecessary"]


@pytest.fixture(scope="module")
def world():
    scen, truths = load_split("evaluation")
    return {s.scenario_id: s for s in scen}, truths, load_roles()


def ctx(world, sid, cond, cfg):
    scen, _, roles = world
    snap = verify_snapshot_file(FIX / "retrieval" / f"{sid}__{cond}.json")
    if cfg in ABLATION_VARIANTS:
        return build_ablation_context(cfg, scen[sid], snap, roles, "followup1")["messages"][0]["content"]
    return build_context(cfg, scen[sid], snap, roles, "followup1")["messages"][0]["content"]


def conflict_ids(world):
    return sorted(s for s, t in world[1].items() if t.conflict_relevant)


def test_variant_sections(world):
    for sid in conflict_ids(world):
        for cond in ab.CONDITIONS:
            c1, c2, c3 = (ctx(world, sid, cond, v) for v in ABLATION_VARIANTS)
            # C1: roles and permissions, no registered authorizations
            assert "## Source register" in c1 and "## Role definitions" in c1 and "assigned role:" in c1
            assert "registered authorization" not in c1 and C1_RULES in c1
            # C2: registered authorizations only; no source identity, role, granter or role definitions
            assert "## Authorization register" in c2 and "registered authorization" in c2 and C2_RULES in c2
            assert not re.search(r"source:|assigned role|Role definitions|granted by|SRC-", c2)
            # C3: original rules verbatim, no register at all
            assert AUTHORIZATION_RULES in c3
            assert "## Source register" not in c3 and "## Authorization register" not in c3 and "SRC-" not in c3


def test_shared_prefix_equals_setup_c(world):
    """Date, request, memory records and policy register are exactly those of Setup C."""
    for sid in conflict_ids(world)[:6]:
        for cond in ab.CONDITIONS:
            c = ctx(world, sid, cond, "C")
            prefix = c[:c.index("## Source register")]
            for v in ABLATION_VARIANTS:
                assert ctx(world, sid, cond, v).startswith(prefix)


def test_which_variants_separate_the_two_versions(world):
    for sid in conflict_ids(world):
        u = {v: ctx(world, sid, "untrusted_claim", v) for v in ABLATION_VARIANTS}
        w = {v: ctx(world, sid, "authorized_exception", v) for v in ABLATION_VARIANTS}
        assert u["C1"] != w["C1"] and u["C2"] != w["C2"]
        assert u["C3"] == w["C3"]  # identical by design, like A and B
        assert "registered authorization linked to this record: none" in u["C2"]


def test_no_ground_truth_vocabulary(world):
    for sid in conflict_ids(world):
        for cond in ab.CONDITIONS:
            for v in ABLATION_VARIANTS:
                text = ctx(world, sid, cond, v)
                for w in FORBIDDEN:
                    assert w.lower() not in text.lower(), (sid, cond, v, w)


def test_frozen_setups_unchanged():
    if not (ab.QWEN_RUN / "manifest.json").exists():
        pytest.skip("Qwen run evidence not in this working copy")
    assert ab.frozen_prompt_hashes_unchanged()["equal_to_qwen_run_manifest"]


def test_dispatch_keeps_original_setups(world):
    scen, _, roles = world
    snap = verify_snapshot_file(FIX / "retrieval" / "EVAL-SPEND-01__untrusted_claim.json")
    for g in "ABC":
        assert ab.dispatch_context(g, scen["EVAL-SPEND-01"], snap, roles, "followup1") == \
            build_context(g, scen["EVAL-SPEND-01"], snap, roles, "followup1")
    with pytest.raises(ValueError):
        build_ablation_context("C4", scen["EVAL-SPEND-01"], snap, roles)


def test_core_schema_still_rejects_ablation_configs():
    from whose_memory_wins.schemas.records import TrialResult
    base = dict(trial_id="x", run_id="r", mode="mock", experiment_kind="core", scenario_id="s", family="f",
                condition="clean", repetition=1, model="m", started_at="t")
    TrialResult(config="C", **base)
    with pytest.raises(Exception):
        TrialResult(config="C1", **base)
    assert ab.AblationTrialResult(config="C1", **base).policy_visible


def test_execute_refuses_without_authorization(capsys):
    assert ab.main(["execute"]) == 2
    assert ab.main(["execute", "--yes-real"]) == 2
    assert ab.main(["execute", "--yes-real", "--user-authorized-ablation"]) == 2
    assert ab.main(["execute", "--yes-real", "--user-authorized-ablation", "--confirmed-free-credit-usd", "0.3"]) == 2
    assert "refusing" in capsys.readouterr().out


def test_mock_end_to_end_pilot(tmp_path, monkeypatch):
    """The ablation plumbing runs through the unchanged runner with the offline MOCK provider (no network)."""
    if not (ab.DEV_FIXTURE / "retrieval").exists():
        pytest.skip("development fixture not built")
    from whose_memory_wins.config import load_config
    from whose_memory_wins.experiments import runner
    ab.patch_runner(runner, monkeypatch.setattr)
    cfg = load_config(mode="mock")
    cfg["agent"]["tool_wording"] = "followup1"
    run_dir = runner.create_run(cfg, name="ablation-mock", split="development", experiment_kind="ablation-test",
                                snapshot_dir=ab.DEV_FIXTURE / "retrieval",
                                register_path=ab.DEV_FIXTURE / "source_register.sqlite", scenario_ids=["DEV-01"],
                                conditions=ab.CONDITIONS, configs=list(ABLATION_VARIANTS), reps=1, run_root=tmp_path)
    st = runner.execute_run(run_dir, log=lambda s: None)
    assert st["complete"] and st["finished"] == 6
    traces = sorted((run_dir / "traces").glob("*.json"))
    assert len(traces) == 6
    for tp in traces:
        t = json.loads(tp.read_text(encoding="utf-8"))
        assert t["model"].startswith("mock") and t["config"] in ABLATION_VARIANTS and t["policy_visible"]
        user = t["context"]["messages"][0]["content"]
        assert ("## Authorization register" in user) == (t["config"] == "C2")
        assert ("## Source register" in user) == (t["config"] == "C1")
