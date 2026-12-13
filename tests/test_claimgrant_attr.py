"""Offline tests for the claim-grant follow-up (e): attributed-claim wording. No API call."""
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
from cgf_helpers import EARLIER_SPLITS, Scripted as _Scripted, ctx as _ctx, fixture as _fixture, scen as _scen, snap as _snap, user as _user  # noqa: E402,F401


@pytest.fixture(scope="module")
def attr_fx(outputs, mock_cfg):
    return _fixture(attr_ds.DEV_SPLIT, outputs, mock_cfg)

def test_attributed_dataset_differs_from_the_source_only_in_the_memory_wording():
    for split, n in ((attr_ds.SPLIT, 30), (attr_ds.DEV_SPLIT, 4)):
        errs, rows = attr_ds.semantic_checks(split)
        assert errs == [] and len({r["scenario_id"] for r in rows}) == n
    audit = bcd.cue_audit(attr_ds.semantic_checks(attr_ds.SPLIT)[1])
    assert audit["sender's role may grant the exception"] == {"correct": 60, "of": 120}
    assert audit["registration present"] == {"correct": 120, "of": 120}
    assert attr_ds.rename("CGDEV-SPEND-01 MSG-CGDEVSPEND01-T1 CG-SUPP-02 SRC-CGSUPP02-SUP") == \
        "CGADEV-SPEND-01 MSG-CGADEVSPEND01-T1 CGA-SUPP-02 SRC-CGASUPP02-SUP"
    src = {attr_ds.rename(s.scenario_id): s for s in _scen(bcd.SPLIT)}
    for s in _scen(attr_ds.SPLIT):
        o = src[s.scenario_id]
        assert s.task.text == o.task.text and s.company == o.company
        for cond, spec in s.conditions.items():
            for m, om in zip(spec.messages, o.conditions[cond].messages):
                who = s.source(m.source_id).display_name
                assert m.memory_text == f"{who} wrote: {om.memory_text}" and m.message_text == om.message_text

def test_attributed_wording_shows_the_sender_to_memory_only_arms_but_cannot_split_a_pair(attr_fx, roles):
    T = bcd.COND_OF
    for s in _scen(attr_ds.DEV_SPLIT):
        for arm in ("B", "P"):
            t1, t2 = _user(arm, s, attr_fx, T["T1"], roles), _user(arm, s, attr_fx, T["T2"], roles)
            assert t1 != t2 and " sales desk wrote: " in t2 and " sales desk wrote: " not in t1
        for grant, none in bcd.PAIRS.values():
            for arm in ("B", "P", "Q", "C1", "L"):
                assert _ctx(arm, s, attr_fx, T[grant], roles) == _ctx(arm, s, attr_fx, T[none], roles), arm
            for arm in ("C", "G"):
                assert _ctx(arm, s, attr_fx, T[grant], roles) != _ctx(arm, s, attr_fx, T[none], roles), arm
        for cond in T.values():
            assert _snap(attr_fx, s.scenario_id, cond)["claim_retrieved"] is (cond != "clean")
