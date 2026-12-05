"""Offline checks for scripts/statistical_audit.py (exploratory audit; no model calls)."""
from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("statistical_audit", ROOT / "scripts" / "statistical_audit.py")
sa = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(sa)


def test_exact_zero_event_bound_and_rule_of_three():
    assert round(sa.exact_upper(24), 3) == 0.117      # 1 - 0.05**(1/24)
    assert abs(sa.exact_upper(1000) - 3 / 1000) < 1e-4  # rule of three is the large-n approximation


def test_icc_extremes():
    assert sa.icc_oneway([[1, 1, 1], [0, 0, 0], [1, 1, 1], [0, 0, 0]]) == pytest.approx(1.0)
    assert sa.icc_oneway([[1, 1, 1], [1, 1, 1]]) is None  # no variation at all


def test_reported_within_model_intervals_reproduce():
    if not sa.FACTS.exists():
        pytest.skip("trial facts not built (run scripts/failure_mode_analysis.py)")
    per = sa.load()
    assert sum(len(per[s]) for s in sa.SCORED_SOURCES) == 1512
    rep = sa.reproduce_and_adjust(per)
    assert rep["family_size"] == 36 and rep["reproduction_mismatches"] == []
    main = sa.main_run_check(per)
    first = next(iter(main.values()))
    assert first["diff_pp"] == 13.9 and first["ci_pp"] == [2.8, 26.4]  # paper Section 5.1
