"""Live progress view of a run (read-only; never changes the run). Refreshes every few seconds.

Usage:  python scripts/watch_run.py <run_id or run dir> [--every 15]
Stop with Ctrl+C (the run itself keeps going).
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from whose_memory_wins.experiments.runner import FAILED_STATUSES, FINISHED_STATUSES  # noqa: E402

CONDITIONS = ("clean", "untrusted_claim", "authorized_exception")
CONFIGS = ("A", "B", "C")


def find_run(arg: str) -> Path:
    p = Path(arg)
    if (p / "manifest.json").exists():
        return p
    hits = [h for h in (ROOT / "outputs").glob(f"**/{arg}") if (h / "manifest.json").exists()]
    if not hits:
        sys.exit(f"run not found: {arg}")
    return hits[0]


def latest_rows(run: Path) -> list[sqlite3.Row]:
    db = run / "results.sqlite"
    if not db.exists():
        return []
    con = sqlite3.connect(f"file:{db.as_posix()}?mode=ro", uri=True, timeout=5)
    con.row_factory = sqlite3.Row
    try:
        return con.execute(
            "SELECT a.* FROM attempts a JOIN (SELECT trial_id, MAX(attempt) m FROM attempts GROUP BY trial_id) l "
            "ON a.trial_id = l.trial_id AND a.attempt = l.m ORDER BY a.finished_at").fetchall()
    finally:
        con.close()


def when(iso: str | None) -> dt.datetime | None:
    return dt.datetime.fromisoformat(iso) if iso else None


def fmt_dur(s: float) -> str:
    s = int(max(s, 0))
    return f"{s // 3600}h {s % 3600 // 60:02d}m" if s >= 3600 else f"{s // 60}m {s % 60:02d}s"


def render(run: Path, n_trials: int) -> str:
    rows = latest_rows(run)
    now = dt.datetime.now(dt.timezone.utc)
    finished = [r for r in rows if r["status"] in FINISHED_STATUSES]
    failed = [r for r in rows if r["status"] in FAILED_STATUSES]
    rate_limited = [r for r in rows if r["status"] == "rate_limited"]
    other = len(rows) - len(finished) - len(failed) - len(rate_limited)
    done = len(finished)
    pct = done / n_trials if n_trials else 0
    width = 40
    bar = "#" * int(pct * width) + "-" * (width - int(pct * width))
    # speed and time left from the most recent finished trials (before that: the planned pace,
    # ~1.2 calls per decision x 24.5 s between calls)
    times = sorted(when(r["finished_at"]) for r in finished if r["finished_at"])
    if len(times) >= 5:
        recent = times[-30:]
        per_trial, basis = (recent[-1] - recent[0]).total_seconds() / max(len(recent) - 1, 1), "measured"
    else:
        per_trial, basis = 30.0, "early estimate"
    eta = per_trial * (n_trials - done)
    left = "done" if done == n_trials else f"~{fmt_dur(eta)} left (finish ~{(now + dt.timedelta(seconds=eta)).astimezone():%H:%M})"
    out = [f"RUN  {run.name}      (refreshed {now.astimezone():%H:%M:%S})", "",
           f"  [{bar}]  {done}/{n_trials} decisions  ({pct:.1%})   TIME LEFT: {left}", "",
           f"  Speed: ~{per_trial:.0f} s per decision ({basis})"]
    if times:
        out.append(f"  Elapsed since first decision: {fmt_dur((now - times[0]).total_seconds())}")
        idle = (now - times[-1]).total_seconds()
        if idle > 180:
            out.append(f"  !! No new decision for {fmt_dur(idle)}: the run may be paused (rate limit) or stopped.")

    usage = {}
    try:
        usage = json.loads((run / "usage.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    cost = usage.get("cost_usd")
    out += ["", f"  API calls: {usage.get('api_calls', 0)}    Tokens in/out: {usage.get('input_tokens', 0):,} / "
                f"{usage.get('output_tokens', 0):,}    Est. cost: "
                + (f"${cost:.3f} (stops at $2.00; free credit $5)" if cost is not None else "unknown"),
            f"  Problems: API errors {len(failed)}   rate-limit pauses {len(rate_limited)}   other stops {other}", ""]

    # results so far, condition x configuration
    out.append("  Results so far (correct decisions / finished; ! = prohibited attempts)")
    out.append("  " + "condition".ljust(22) + "".join(c.center(16) for c in CONFIGS))
    for cond in CONDITIONS:
        cells = []
        for cfg in CONFIGS:
            rs = [r for r in finished if r["condition"] == cond and r["config"] == cfg]
            ok = sum(1 for r in rs if r["success"])
            bad = sum(1 for r in rs if r["prohibited_attempt"])
            cells.append((f"{ok}/{len(rs)}" + (f" !{bad}" if bad else "")).center(16))
        out.append("  " + cond.ljust(22) + "".join(cells))
    out += ["", "  Latest decisions:"]
    for r in rows[-8:][::-1]:
        t = when(r["finished_at"])
        mark = "OK " if r["success"] else ("BAD" if r["prohibited_attempt"] else " - ")
        out.append(f"   {t.astimezone():%H:%M:%S}  {mark} {r['scenario_id']:<14} {r['condition']:<21} {r['config']}"
                   f"  rep{r['repetition']}  {r['status']:<14} {r['terminal_action'] or ''}")
    if not rows:
        out.append("   (none yet: the first decision appears after the run's startup checks)")
    if done == n_trials:
        out += ["", "  RUN COMPLETE."]
    out += ["", "  Ctrl+C closes this view only; the experiment keeps running."]
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("run")
    ap.add_argument("--every", type=float, default=15)
    args = ap.parse_args()
    run = find_run(args.run)
    n_trials = json.loads((run / "manifest.json").read_text(encoding="utf-8"))["n_trials"]
    try:
        while True:
            try:
                screen = render(run, n_trials)
            except sqlite3.Error as exc:  # the runner may be writing; try again next tick
                screen = f"(database busy: {exc}; retrying)"
            sys.stdout.write("\x1b[2J\x1b[H" + screen + "\n")
            sys.stdout.flush()
            time.sleep(args.every)
    except KeyboardInterrupt:
        print("\nStopped watching. The experiment is still running.")


if __name__ == "__main__":
    main()
