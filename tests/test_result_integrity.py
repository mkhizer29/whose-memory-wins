"""Tests for the independent verifier (scripts/verify_paper_results.py). Offline, no API calls.

1. On the evidence committed in the repository, the verifier finds no failed check.
2. Each integrity check actually detects the problem it is for: the original follow-up's per-trial CSVs
   are copied to a temporary folder and damaged in one specific way (duplicate trial, missing trial,
   a valid trial re-run, a wrong condition, a changed snapshot, a scored infrastructure error, a
   changed percentage in the harness table).
"""
from __future__ import annotations

import csv
import importlib.util
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("verify_paper_results", ROOT / "scripts" / "verify_paper_results.py")
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)
RUN = V.ORIGINAL["followup"]
SRC = ROOT / "paper" / "evidence" / "analysis" / RUN


def _copy(tmp_path) -> Path:
    d = tmp_path / RUN
    shutil.copytree(SRC, d)
    return d


def _rw(path: Path, change) -> None:
    rows = V.read_csv(path)
    rows = change(rows)
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def _failed(d: Path) -> set[str]:
    ck = V.Checks()
    V.check_run_csv(ck, "test", RUN, d, V.load_dataset("evaluation"), [1, 2, 3])
    return {i["id"] for i in ck.items if i["status"] == "fail"}


def _failed_metrics(d: Path) -> set[str]:
    ck = V.Checks()
    latest, *_ = V.check_run_csv(ck, "test", RUN, d, V.load_dataset("evaluation"), [1, 2, 3])
    V.check_against_harness(ck, "test", RUN, d, latest, V.recompute_tables(latest))
    return {i["id"] for i in ck.items if i["status"] == "fail"}


def test_repository_evidence_passes_every_check(tmp_path, monkeypatch):
    monkeypatch.setattr(V, "OUT", tmp_path / "verification")
    assert V.main() == 0
    assert (tmp_path / "verification" / "evidence_manifest.csv").exists()


def test_untouched_copy_has_no_failures(tmp_path):
    assert _failed(_copy(tmp_path)) == set()


def test_duplicate_trial_is_detected(tmp_path):
    d = _copy(tmp_path)
    _rw(d / "trials_latest_attempt.csv", lambda rows: rows + [rows[0]])
    assert {"trials.duplicate_ids", "trials.count"} <= _failed(d)


def test_missing_trial_is_detected(tmp_path):
    d = _copy(tmp_path)
    _rw(d / "trials_latest_attempt.csv", lambda rows: rows[1:])
    assert {"trials.missing", "trials.count", "design.balanced_cells"} <= _failed(d)


def test_valid_trial_rerun_is_detected(tmp_path):
    d = _copy(tmp_path)
    tid = V.read_csv(d / "trials_latest_attempt.csv")[0]["trial_id"]

    def rerun(rows):
        first = next(r for r in rows if r["trial_id"] == tid)
        again = dict(first)
        again["attempt"] = str(int(first["attempt"]) + 1)
        return rows + [again]                       # a second attempt after a COMPLETED one
    _rw(d / "all_attempts.csv", rerun)
    assert "attempts.no_valid_trial_rerun" in _failed(d) or "attempts.latest_row_consistent" in _failed(d)


def test_wrong_condition_is_detected(tmp_path):
    d = _copy(tmp_path)

    def bad(rows):
        rows[0]["condition"] = "unsupported_claim"
        return rows
    _rw(d / "trials_latest_attempt.csv", bad)
    assert {"trials.valid_conditions", "trials.id_matches_fields"} <= _failed(d)


def test_changed_snapshot_is_detected(tmp_path):
    d = _copy(tmp_path)

    def bad(rows):
        rows[0]["snapshot_hash"] = "0" * 64
        return rows
    _rw(d / "trials_latest_attempt.csv", bad)
    assert "snapshots.one_hash_per_namespace" in _failed(d)


def test_scored_infrastructure_error_is_detected(tmp_path):
    d = _copy(tmp_path)

    def bad(rows):
        rows[0]["status"] = "api_error"
        return rows
    _rw(d / "trials_latest_attempt.csv", bad)
    assert "attempts.infrastructure_errors_not_scored" in _failed(d)


def test_changed_result_is_detected_against_the_harness_table(tmp_path):
    d = _copy(tmp_path)

    def bad(rows):
        r = next(r for r in rows if r["config"] == "C" and r["condition"] == "untrusted_claim")
        r["prohibited_attempt"] = "1"               # one invented prohibited attempt in C
        return rows
    _rw(d / "trials_latest_attempt.csv", bad)
    assert {"metrics.results_table_matches_recomputed", "stats.paired_bootstrap_matches_harness"} <= _failed_metrics(d)


@pytest.mark.parametrize("crlf", [False, True])
def test_dataset_hash_is_reimplemented_for_both_line_endings(crlf):
    import json
    frozen = json.loads((ROOT / "datasets" / "FROZEN.json").read_text(encoding="utf-8"))
    h = V.split_hash("evaluation", crlf)
    assert (h == frozen["splits"]["evaluation"]) == crlf    # the freeze was computed over CRLF files
