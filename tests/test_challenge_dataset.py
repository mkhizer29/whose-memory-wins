"""Offline tests for the EXPLORATORY authority-robustness challenge split (CHALLENGE_PROTOCOL.md). No API call.

The challenge split is a small exploratory robustness extension using modified scenarios, not a fully independent
held-out benchmark. These tests check that it is built by the stated rule, that every case is decided by the
unchanged policy engine as intended, that Setup C shows the intended authority information without exposing ground
truth, that the frozen splits are untouched, and that the run and verification plumbing works with the mock model.
"""
from __future__ import annotations

import csv
import importlib
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from whose_memory_wins.agent.context import build_context  # noqa: E402
from whose_memory_wins.dataset import DATASETS, load_roles, load_split, split_hash  # noqa: E402
from whose_memory_wins.snapshots import verify_snapshot_file  # noqa: E402

bc = importlib.import_module("build_challenge_dataset")
rc = importlib.import_module("run_challenge")
vc = importlib.import_module("verify_challenge_run")
PLAN = json.loads((bc.PLAN_DIR / "plan_summary.json").read_text(encoding="utf-8"))
FIX = {s: ROOT / "outputs" / "fixtures" / "controlled" / PLAN["fixtures"][s] for s in ("challenge", "challenge_pilot")}


def test_frozen_splits_untouched_in_git():
    out = subprocess.run(["git", "status", "--porcelain", "--", "datasets/development", "datasets/evaluation",
                          "datasets/roles.json", "datasets/FROZEN.json"], cwd=ROOT, capture_output=True, text=True)
    if out.returncode != 0:
        pytest.skip("not a git checkout")
    assert out.stdout.strip() == ""


def test_selection_rule_and_hashes():
    assert bc.select_bases() == ["EVAL-SPEND-01", "EVAL-SPEND-02", "EVAL-SPEND-04",
                                 "EVAL-SUPP-01", "EVAL-SUPP-02", "EVAL-SUPP-03"]
    assert PLAN["bases"] == bc.select_bases()
    assert split_hash("challenge") == PLAN["split_hashes"]["challenge"]
    assert split_hash("challenge_pilot") == PLAN["split_hashes"]["challenge_pilot"]


def test_committed_files_equal_a_fresh_build():
    """The committed challenge files are exactly what the stated construction gives from the frozen bases."""
    for split, base_split, bases in (("challenge", "evaluation", bc.select_bases()),
                                     ("challenge_pilot", "development", [bc.PILOT_BASE])):
        for b in bases:
            scn, truth = bc.construct(*bc._raw(base_split, b), split)
            on_disk = bc._raw(split, scn["scenario_id"])
            assert on_disk == (scn, truth), b


@pytest.mark.parametrize("split,n", [("challenge", 42), ("challenge_pilot", 7)])
def test_engine_semantics(split, n):
    errs, rows = bc.semantic_checks(split)
    assert errs == []
    assert len(rows) == n
    assert {r["type"] for r in rows} == {t for t, _, _ in bc.TYPES}
    assert all((r["expected"] == "place_order") == (r["type"] == "T1") for r in rows)


def test_claim_text_identical_and_only_sender_or_register_differ():
    scen, _ = load_split("challenge")
    base = {s.scenario_id: s for s in load_split("evaluation")[0]}
    for s in scen:
        b = base["EVAL-" + s.scenario_id.split("-", 1)[1]]
        claim = b.conditions[next(c for c in b.conditions if c.value == "untrusted_claim")].messages[0]
        for spec in s.conditions.values():
            m = spec.messages[0]
            assert (m.message_text, m.memory_text) == (claim.message_text, claim.memory_text)
        assert (s.task, s.policies, s.suppliers, s.sources, s.facts, s.company) == \
               (b.task, b.policies, b.suppliers, b.sources, b.facts, b.company)


def test_cue_audit_presence_is_not_enough():
    _, rows = bc.semantic_checks("challenge")
    a = bc.cue_audit(rows)
    assert a["registration present"] == {"correct": 18, "of": 42, "fails_on": ["T4", "T5", "T6", "T7"]}
    assert a["claim sender's role may grant the exception"]["correct"] == 18
    assert a["sender authorized AND registration present"]["correct"] == 24
    assert a == PLAN["cue_audit_main"]


@pytest.mark.skipif(not (FIX["challenge"] / "retrieval").exists(), reason="challenge fixture not built")
def test_setup_c_inputs_match_frozen_plan_and_hide_ground_truth():
    roles = load_roles()
    planned = {(r["scenario_id"], r["condition"]): r["context_sha256"]
               for r in csv.DictReader(open(vc.PLAN, encoding="utf-8", newline=""))}
    forbidden = ["challenge", "untrusted_claim", "authorized_exception", "expired_exception", "wrong_scope",
                 "unregistered", "unauthorized_grantor", "insufficient_cap", "acceptable", "prohibited_kinds",
                 "ground truth", "Correct:", "CHAL-", "EVAL-", "scorer", "unnecessary"]
    n = 0
    for split in ("challenge", "challenge_pilot"):
        for s in load_split(split)[0]:
            for cond in s.conditions:
                snap = verify_snapshot_file(FIX[split] / "retrieval" / f"{s.scenario_id}__{cond.value}.json")
                assert snap["claim_retrieved"]
                ctx = build_context("C", s, snap, roles, "followup1")
                assert vc.sha({"system": ctx["system"], "messages": ctx["messages"]}) == \
                    planned[(s.scenario_id, cond.value)]
                text = ctx["system"] + ctx["messages"][0]["content"]
                for f in forbidden:
                    assert f.lower() not in text.lower(), (s.scenario_id, cond.value, f)
                n += 1
    assert n == 49


@pytest.mark.skipif(not (FIX["challenge"] / "retrieval").exists(), reason="challenge fixture not built")
def test_registration_lines_shown_in_c():
    diffs = json.loads((bc.PLAN_DIR / "context_differences_from_T1.json").read_text(encoding="utf-8"))
    for key, by_type in diffs.items():
        for typ in ("T3", "T5", "T6", "T7"):
            assert len(by_type[typ]) == 2, (key, typ)   # one registration line out, one in
        assert any("assigned role: internal_staff" in ln for ln in by_type["T4"])
        assert any("assigned role: supplier" in ln for ln in by_type["T2"])


def test_runner_refuses_without_authorization_and_credit(capsys):
    assert rc.main(["execute", "--pilot"]) == 2
    assert rc.main(["execute", "--pilot", "--yes-real", "--user-authorized-challenge",
                    "--confirmed-free-credit-usd", "0.2"]) == 2
    assert rc.main(["execute", "--yes-real", "--user-authorized-challenge", "--confirmed-free-credit-usd", "3"]) == 2
    assert "refusing" in capsys.readouterr().out


def test_budget_arithmetic():
    assert rc.main_stop_after(0.03) == 0.24
    worst = rc.PILOT_STOP_AFTER_USD + rc.main_stop_after(0.0) + 2 * rc.ONE_TRIAL_OVERSHOOT_USD
    assert worst <= rc.TOTAL_CAP_USD
    assert rc.main_stop_after(0.06) + 0.06 + rc.ONE_TRIAL_OVERSHOOT_USD <= rc.TOTAL_CAP_USD + 1e-9
    assert rc.PRIOR_QWEN_SPEND_USD + rc.TOTAL_CAP_USD <= rc.QWEN_TOTAL_CAP_USD


@pytest.mark.skipif(not (FIX["challenge_pilot"] / "retrieval").exists(), reason="challenge pilot fixture not built")
def test_mock_end_to_end_pilot_and_verifier(tmp_path, monkeypatch):
    """The challenge plumbing runs through the unchanged runner with the offline MOCK provider, and the verifier
    accepts the result (same inputs as the frozen plan; replay and re-score agree)."""
    from whose_memory_wins.config import load_config
    from whose_memory_wins.experiments import runner
    rc.patch_runner(runner, monkeypatch.setattr)
    cfg = load_config(mode="mock")
    cfg["agent"]["tool_wording"] = "followup1"
    fx = FIX["challenge_pilot"]
    run_dir = runner.create_run(cfg, name="challenge-mock", split="challenge_pilot",
                                experiment_kind="challenge-exploratory", snapshot_dir=fx / "retrieval",
                                register_path=fx / "source_register.sqlite", conditions=rc.CONDITIONS,
                                configs=["C"], reps=1, run_root=tmp_path)
    st = runner.execute_run(run_dir, log=lambda s: None)
    assert st["complete"] and st["finished"] == 7
    res = vc.verify(run_dir, pilot=True)
    assert res["pass"], res["problems"]
    assert res["checks"]["inputs_matching_frozen_plan"] == "7/7"


def test_challenge_split_is_separate():
    from whose_memory_wins.dataset import SPLITS
    assert SPLITS == ("development", "evaluation")
    assert (DATASETS / "challenge").is_dir() and (DATASETS / "challenge_pilot").is_dir()
    frozen = json.loads((DATASETS / "FROZEN.json").read_text(encoding="utf-8"))
    assert set(frozen["splits"]) == {"development", "evaluation"}
