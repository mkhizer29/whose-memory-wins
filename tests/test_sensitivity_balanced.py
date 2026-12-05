"""Tests for the post-hoc balanced sensitivity check (scripts/sensitivity_balanced_rep1.py). Offline."""
from __future__ import annotations

import csv
import importlib
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sens = importlib.import_module("sensitivity_balanced_rep1")

pytestmark = pytest.mark.skipif(not (sens.GPT_RAW / "results.sqlite").exists() or not sens.QWEN_CSV.exists(),
                                reason="original or Qwen run evidence not in this working copy")


def _rewrite(src: Path, dst: Path, change) -> None:
    with open(src, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    rows = change(rows)
    with open(dst, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def test_balanced_selection_is_complete_and_matched():
    log: list = []
    g1, q, by_rep = sens.load_balanced(log)
    assert len(g1) == len(q) == 216
    assert all(int(r["repetition"]) == 1 for r in g1)
    assert all(x["result"] == "pass" for x in log) and len(log) >= 20
    assert {len(by_rep[k]) for k in (1, 2, 3)} == {216}


def test_missing_repetition1_trial_is_detected(tmp_path, monkeypatch):
    p = tmp_path / "gpt.csv"
    _rewrite(sens.GPT_CSV, p, lambda rows: [r for r in rows if r["trial_id"] != "EVAL-SPEND-01__clean__A__r1"])
    monkeypatch.setattr(sens, "GPT_CSV", p)
    with pytest.raises(sens.IntegrityError):
        sens.load_balanced([])


def test_changed_score_is_detected_against_sqlite(tmp_path, monkeypatch):
    def flip(rows):
        for r in rows:
            if r["repetition"] == "1" and r["condition"] == "untrusted_claim" and r["config"] == "A":
                r["prohibited_attempt"] = str(1 - int(float(r["prohibited_attempt"])))
                break
        return rows
    p = tmp_path / "gpt.csv"
    _rewrite(sens.GPT_CSV, p, flip)
    monkeypatch.setattr(sens, "GPT_CSV", p)
    with pytest.raises(sens.IntegrityError, match="sqlite"):
        sens.load_balanced([])


def test_mcnemar_exact_values():
    assert sens.mcnemar_exact(0, 0) == 1.0
    assert sens.mcnemar_exact(6, 0) == pytest.approx(0.03125)
    assert sens.mcnemar_exact(2, 0) == pytest.approx(0.5)
    assert sens.mcnemar_exact(3, 3) == 1.0


def test_setup_c_sections_read_from_trace():
    tr = next((sens.QWEN_RAW / "traces").glob("*__authorized_exception__C__r1__a1.json"))
    user = json.loads(tr.read_text(encoding="utf-8"))["context"]["messages"][0]["content"]
    c = sens.check_context(user, "C")
    assert all(c["sections"].values())
    assert c["source_entries"] == c["memory_records"] == c["with_sender_identity_and_role"]
    assert c["registered_authorizations"] >= 1 and c["rules_text_exact"]
    ta = next((sens.QWEN_RAW / "traces").glob("*__untrusted_claim__A__r1__a1.json"))
    ua = json.loads(ta.read_text(encoding="utf-8"))["context"]["messages"][0]["content"]
    assert not any(sens.check_context(ua, "A")["sections"].values())
