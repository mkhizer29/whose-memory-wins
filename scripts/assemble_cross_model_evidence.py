"""Assemble the cross-model (Qwen 3.8 27B) evidence under paper/evidence/cross_model/. Offline; no API calls.

For every Qwen run in outputs/runs/ (pilot and evaluation runs whose ID starts with ``real-qwen-``):
  * regenerates the harness's own analysis (per-trial CSVs, metrics.json, charts) into
    ``cross_model/analysis/<run>/`` (pilot: ``cross_model/pilot_results/<run>/``);
  * copies the raw run (manifest.json, usage.json, session_log.jsonl, results.sqlite, every trace) into
    ``cross_model/runs/<run>/``;
and copies the captured terminal output of each command from ``../logs/`` (or ``--logs DIR``) into
``cross_model/execution_logs/``, plus the run config. Absolute local paths are replaced by ``<project>``
and ``<home>``. Every copied text file is scanned for key-like strings and local paths; the script exits
with an error if any is found. ``.env`` is never read or copied.

Run from the project root:  python scripts/assemble_cross_model_evidence.py [--logs DIR]
"""
from __future__ import annotations

import argparse
import json
import platform
import re
import shutil
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
XM = ROOT / "paper" / "evidence" / "cross_model"
SECRET = re.compile(r"(csk-[A-Za-z0-9]{8,}|gsk_[A-Za-z0-9]{8,}|sk-[A-Za-z0-9_-]{16,}|sk-ant-[A-Za-z0-9_-]{8,}|"
                    r"(CEREBRAS|GROQ|ANTHROPIC|OPENAI)_API_KEY\s*=\s*\S+)")


def _variants(p: Path) -> list[str]:
    s = str(p)
    out = {s, s.replace("\\", "\\\\"), s.replace("\\", "/")}
    try:  # also the short (8.3) and long spellings of the same folder
        r = str(p.resolve())
        out |= {r, r.replace("\\", "\\\\"), r.replace("\\", "/")}
    except OSError:
        pass
    return sorted(out, key=len, reverse=True)


PROJECT = _variants(ROOT)
HOME = _variants(Path.home())


def redact(text: str) -> str:
    for p in PROJECT:
        text = text.replace(p, "<project>")
    for p in HOME:
        text = text.replace(p, "<home>")
    return text


def copy_text(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(redact(src.read_text(encoding="utf-8")), encoding="utf-8")


def redact_sqlite(path: Path) -> None:
    """Replace local paths inside text columns of the copied database (trace_file is relative already)."""
    con = sqlite3.connect(path)
    for (table,) in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall():
        cols = [r[1] for r in con.execute(f"PRAGMA table_info({table})") if (r[2] or "").upper() in ("TEXT", "")]
        for c in cols:
            for p in PROJECT + HOME:
                rep = "<project>" if p in PROJECT else "<home>"
                con.execute(f"UPDATE {table} SET {c} = REPLACE({c}, ?, ?) WHERE {c} LIKE ?", (p, rep, f"%{p}%"))
    con.commit()
    con.close()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--logs", type=Path, default=ROOT.parent / "logs", help="folder with captured command output")
    args = ap.parse_args()
    from whose_memory_wins.analysis.report import write_report

    runs = sorted(p for p in (ROOT / "outputs" / "runs").glob("real-qwen-*") if (p / "manifest.json").exists())
    if not runs:
        print("no Qwen runs in outputs/runs/")
        return 1
    for src in runs:
        run = src.name
        pilot = "pilot" in run
        adir = XM / ("pilot_results" if pilot else "analysis") / run
        if adir.exists():
            shutil.rmtree(adir)
        write_report(src, adir)
        for f in adir.rglob("*"):
            if f.suffix in (".csv", ".json", ".txt"):
                f.write_text(redact(f.read_text(encoding="utf-8")), encoding="utf-8")
        rdir = XM / "runs" / run
        if rdir.exists():
            shutil.rmtree(rdir)
        for name in ("manifest.json", "usage.json", "session_log.jsonl"):
            if (src / name).exists():
                copy_text(src / name, rdir / name)
        for tr in sorted((src / "traces").glob("*.json")):
            copy_text(tr, rdir / "traces" / tr.name)
        shutil.copy2(src / "results.sqlite", rdir / "results.sqlite")
        redact_sqlite(rdir / "results.sqlite")
        print(f"{run}: analysis -> {adir.relative_to(ROOT).as_posix()}, raw -> {rdir.relative_to(ROOT).as_posix()}")

    if args.logs.exists():
        ldir = XM / "execution_logs"
        ldir.mkdir(parents=True, exist_ok=True)
        for log in sorted(args.logs.glob("*.log")):
            copy_text(log, ldir / log.name)
    copy_text(ROOT / "configs" / "cerebras-qwen-followup.yaml", XM / "inputs" / "cerebras-qwen-followup.yaml")
    copy_text(ROOT / "configs" / "cerebras-followup.yaml", XM / "inputs" / "cerebras-followup.yaml")

    # environment record (software versions from the first evaluation manifest + this machine)
    ev = [r for r in runs if "pilot" not in r.name]
    m = json.loads((ev[0] if ev else runs[0]).joinpath("manifest.json").read_text(encoding="utf-8"))
    env = {"recorded_from_manifest": m["run_id"], "harness_environment": m["environment"],
           "python_implementation": platform.python_implementation(), "machine": platform.machine(),
           "processor": platform.processor(), "os": platform.platform(),
           "inference": "remote, Cerebras Shared Inference (api.cerebras.ai); hardware and serving configuration "
                        "are not reported per request and are not claimed here"}
    (XM / "environment.json").write_text(redact(json.dumps(env, indent=2)), encoding="utf-8")
    run_cfg = {r.name: {k: json.loads((r / "manifest.json").read_text(encoding="utf-8"))[k]
                        for k in ("run_id", "created_at", "split", "n_trials", "reps", "rep_start", "seed", "tool_wording",
                                  "dataset_hash", "prompt_hashes", "config_hash", "decision_model", "frozen_check",
                                  "scoring_version") if k in json.loads((r / "manifest.json").read_text(encoding="utf-8"))}
               for r in runs}
    (XM / "run_config.json").write_text(redact(json.dumps(run_cfg, indent=2)), encoding="utf-8")

    bad = []
    for f in XM.rglob("*"):
        if f.is_file() and f.name.startswith(".env"):
            bad.append(f"env file present: {f}")
        if f.is_file() and f.suffix in (".json", ".jsonl", ".csv", ".txt", ".md", ".yaml", ".log"):
            t = f.read_text(encoding="utf-8", errors="ignore")
            if SECRET.search(t):
                bad.append(f"key-like string in {f}")
            if any(h in t for h in HOME):
                bad.append(f"local path left in {f}")
    if bad:
        print("\n".join(bad))
        return 1
    n = sum(1 for f in XM.rglob("*") if f.is_file())
    size = sum(f.stat().st_size for f in XM.rglob("*") if f.is_file()) / 1e6
    print(f"cross-model evidence OK: {n} files, {size:.1f} MB, no .env, no key-like strings, local paths redacted")
    return 0


if __name__ == "__main__":
    sys.exit(main())
