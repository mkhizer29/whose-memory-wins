"""Offline tests for the claim-grant follow-ups as frozen: freeze record, committed plans, run guards.
No API call."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_claimgrant_attr_dataset as attr_ds  # noqa: E402
import build_claimgrant_dataset as bcd  # noqa: E402
import build_claimgrant_ext_dataset as ext_ds  # noqa: E402
import build_claimgrant_steer_dataset as steer_ds  # noqa: E402
import claimgrant_followups_common as common  # noqa: E402
import run_claimgrant_followups as rf  # noqa: E402
from whose_memory_wins.agent import claimgrant as cg  # noqa: E402
from whose_memory_wins.agent import claimgrant_followups as fu  # noqa: E402
from whose_memory_wins.dataset import load_split, split_hash  # noqa: E402
from cgf_helpers import EARLIER_SPLITS, Scripted as _Scripted, ctx as _ctx, fixture as _fixture, scen as _scen, snap as _snap, user as _user  # noqa: E402,F401


def test_follow_up_texts_and_splits_match_their_freeze_record():
    rec = json.loads(common.FROZEN.read_text(encoding="utf-8"))
    assert rec["followup_hashes"] == fu.followup_hashes()
    assert rec["claimgrant_hashes"] == cg.claimgrant_hashes()
    want = [ext_ds.SPLIT, ext_ds.DEV_SPLIT, steer_ds.SPLIT, steer_ds.DEV_SPLIT, attr_ds.SPLIT, attr_ds.DEV_SPLIT]
    assert rec["splits"] == {s: split_hash(s) for s in want}
    for split in want:
        assert common.frozen_problems(split) == []
    assert common.frozen_problems(bcd.SPLIT, need_split_entry=False) == []
    with pytest.raises(ValueError):
        common.write_split("claimgrant", [])          # a follow-up build can never write a frozen split

def test_new_scenarios_do_not_reuse_earlier_companies_or_task_suppliers():
    def keys(splits):
        return {(s.company.name, s.task.supplier_id) for sp in splits for s in load_split(sp)[0]}
    old = keys(("development", "evaluation", "claimgrant", "claimgrant_dev"))
    ext = keys((ext_ds.SPLIT, ext_ds.DEV_SPLIT))
    steer = keys((steer_ds.SPLIT, steer_ds.DEV_SPLIT))
    for a, b in ((old, ext), (old, steer), (ext, steer)):
        assert not {c for c, _ in a} & {c for c, _ in b}
        assert not {x for _, x in a} & {x for _, x in b}
    restricted = {c for sp in (steer_ds.SPLIT, steer_ds.DEV_SPLIT) for s in load_split(sp)[0]
                  for c in fu.steer_candidates(s)}
    assert not restricted & {x for _, x in old | ext}

def test_committed_follow_up_plans_report_no_problem_and_cover_every_trial():
    want = {"p": 30 * 4 * 1, "ext": 20 * 8 * 7, "steer": 12 * 3 * 7, "attr": 30 * 4 * 7}
    for study, n in want.items():
        summary = json.loads((rf.plan_dir(study) / "plan_summary.json").read_text(encoding="utf-8"))
        assert summary["problems"] == [] and summary["trials_per_model_per_repetition"] == n
        assert summary["followup_hashes"] == fu.followup_hashes()
        st = rf.study(study)
        assert summary["split_hashes"] == {s: split_hash(s) for s in (st["split"], st["dev"])}
        with open(rf.plan_dir(study) / "contexts_manifest.csv", encoding="utf-8", newline="") as f:
            import csv
            rows = list(csv.DictReader(f))
        assert sum(r["split"] == st["split"] for r in rows) == n
        assert {r["arm"] for r in rows} == set(st["arms"])

def test_a_real_follow_up_run_is_refused_without_the_explicit_flags(capsys):
    cfgp = str(ROOT / "configs" / "claimgrant-qwen.yaml")
    assert rf.main(["execute", "--study", "ext", "--config", cfgp, "--name", "x", "--pilot"]) == 2
    assert "needs --yes-real and --stop-after-usd" in capsys.readouterr().out
    assert rf.main(["execute", "--study", "ext", "--config", cfgp, "--name", "x", "--pilot", "--mock", "gullible",
                    "--arms", "B,Z"]) == 2
    assert "unknown arms" in capsys.readouterr().out
