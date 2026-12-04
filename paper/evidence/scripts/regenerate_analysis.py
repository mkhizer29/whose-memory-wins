"""Regenerate the harness analysis for both evaluation runs OFFLINE into paper/evidence/analysis/.
Uses the project's own analysis code (whose_memory_wins.analysis.report.write_report). No API calls;
outputs/ is only read, never written.   Run: .venv/Scripts/python.exe paper/evidence/scripts/regenerate_analysis.py
"""
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "src"))
from whose_memory_wins.analysis.report import write_report  # noqa: E402
for run in ("real-main-20261203-183737", "real-followup1-20261204-112357"):
    out = ROOT / "paper" / "evidence" / "analysis" / run
    write_report(ROOT / "outputs" / "runs" / run, out)
    print("wrote", out)
