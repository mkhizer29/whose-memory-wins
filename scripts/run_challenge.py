"""EXPLORATORY authority-robustness challenge run (Qwen 3.8 27B, Setup C unchanged). NOT part of the frozen study.

A small exploratory robustness extension using modified scenarios, not a fully independent held-out benchmark.
Protocol: paper/evidence/cross_model/CHALLENGE_PROTOCOL.md (frozen and committed before any call).
Dataset and offline plan: scripts/build_challenge_dataset.py (build, check).

  execute  (REAL API CALLS; costs money). Refuses unless ALL of these are given:
             --yes-real                         the usual real-mode confirmation
             --user-authorized-challenge        the project owner explicitly approved this run
             --confirmed-free-credit-usd X      remaining Cerebras free-trial credit; must be >= the total cap
                                                (USD 0.30) plus a USD 0.10 margin
           --pilot runs the 7-trial development pilot (CHAL-DEV-01, split challenge_pilot); otherwise the 42-trial
           design (6 scenarios x 7 conditions x Setup C x 1 repetition). The main run also refuses unless a
           verified pilot run folder is given with --pilot-run, and sets its stop-after threshold so that pilot +
           main cannot exceed USD 0.30 (plus at most one trial's overshoot, which is budgeted for).
  resume   re-runs trials of an existing run that ended without a scored result (API error), with the same limits.

Run from the project root.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Literal

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from whose_memory_wins.schemas.records import TrialResult  # noqa: E402

XM = ROOT / "paper" / "evidence" / "cross_model"
PLAN_DIR = XM / "challenge" / "plan"
CONFIG = ROOT / "configs" / "cerebras-qwen-followup.yaml"
FIXTURES = ROOT / "outputs" / "fixtures" / "controlled"
CONDITIONS = ["authorized_exception", "untrusted_claim", "unregistered_authorized_claim",
              "unauthorized_grantor_exception", "expired_exception", "wrong_scope_exception",
              "insufficient_cap_exception"]
TOTAL_CAP_USD = 0.30            # whole challenge experiment, pilot + main + retries (user's limit)
PILOT_STOP_AFTER_USD = 0.04
MAIN_STOP_AFTER_MAX_USD = 0.24
ONE_TRIAL_OVERSHOOT_USD = 0.006  # the largest Qwen Setup-C claim trial so far cost USD 0.0056 (plan_summary.json)
PILOT_MAX_API_CALLS = 30         # 7 trials x at most 4 model calls = 28
MAIN_MAX_API_CALLS = 170         # 42 x 4 = 168
CREDIT_MARGIN_USD = 0.10
PRIOR_QWEN_SPEND_USD = 0.9899    # cross-model 0.6132 + ablation 0.3767 (harness estimates)
QWEN_TOTAL_CAP_USD = 1.80


class ChallengeTrialResult(TrialResult):
    """TrialResult that also accepts the challenge's experiment kind. Process-local; the core schema is unchanged."""
    experiment_kind: Literal["core", "ingestion", "diagnostic_removal", "challenge-exploratory"]


def patch_runner(runner, setattr_=setattr) -> None:
    setattr_(runner, "TrialResult", ChallengeTrialResult)


def fixture_for(split: str) -> Path:
    plan = json.loads((PLAN_DIR / "plan_summary.json").read_text(encoding="utf-8"))
    return FIXTURES / plan["fixtures"][split]


def run_cost(run_dir: Path) -> float:
    return float(json.loads((Path(run_dir) / "usage.json").read_text(encoding="utf-8")).get("cost_usd") or 0.0)


def main_stop_after(pilot_cost: float) -> float:
    return round(min(MAIN_STOP_AFTER_MAX_USD, TOTAL_CAP_USD - pilot_cost - ONE_TRIAL_OVERSHOOT_USD), 4)


def _guard(args) -> str | None:
    if not (args.yes_real and args.user_authorized_challenge):
        return "--yes-real and --user-authorized-challenge are both required"
    need = TOTAL_CAP_USD + CREDIT_MARGIN_USD
    if args.confirmed_free_credit_usd is None or args.confirmed_free_credit_usd < need:
        return f"confirmed remaining free credit must be >= USD {need:.2f}"
    if PRIOR_QWEN_SPEND_USD + TOTAL_CAP_USD > QWEN_TOTAL_CAP_USD:
        return "would exceed the original total Qwen budget"
    return None


def cmd_execute(args) -> int:
    """REAL calls. Never run without the project owner's explicit approval."""
    why = _guard(args)
    if why:
        print(f"refusing: {why}")
        return 2
    from whose_memory_wins.config import load_config, missing_credentials, validate_config
    from whose_memory_wins.experiments import runner
    cfg = load_config(CONFIG)
    if args.pilot:
        stop_after, calls, split, scen_ids = PILOT_STOP_AFTER_USD, PILOT_MAX_API_CALLS, "challenge_pilot", ["CHAL-DEV-01"]
        pilot_cost = None
    else:
        if not args.pilot_run:
            print("refusing: the main run needs --pilot-run <verified pilot run folder>")
            return 2
        sys.path.insert(0, str(ROOT / "scripts"))
        from verify_challenge_run import verify
        res = verify(Path(args.pilot_run), pilot=True)
        if not res["pass"]:
            print(f"refusing: the pilot run does not verify: {res['problems'][:5]}")
            return 2
        pilot_cost = run_cost(Path(args.pilot_run))
        stop_after, calls, split = main_stop_after(pilot_cost), MAIN_MAX_API_CALLS, "challenge"
        scen_ids = None
        if stop_after < 0.15:
            print(f"refusing: only USD {stop_after} would remain for the main run")
            return 2
    cfg["pricing"]["stop_after_cost_usd"] = stop_after
    cfg["limits"]["max_api_calls"] = calls
    errs = validate_config(cfg) + missing_credentials(cfg, ("decision_model",))
    if errs:
        print(f"refusing: {errs}")
        return 2
    fixture = fixture_for(split)
    patch_runner(runner)  # this process only; the core schema is unchanged
    run_dir = runner.create_run(
        cfg, name="qwen-challenge-pilot" if args.pilot else "qwen-challenge-r1", split=split,
        experiment_kind="challenge-exploratory", snapshot_dir=fixture / "retrieval",
        register_path=fixture / "source_register.sqlite", scenario_ids=scen_ids,
        conditions=CONDITIONS, configs=["C"], reps=1,
        extra={"challenge": {"protocol": "paper/evidence/cross_model/CHALLENGE_PROTOCOL.md",
                             "label": "small exploratory robustness extension using modified scenarios, "
                                      "not a fully independent held-out benchmark",
                             "plan_contexts_manifest": "paper/evidence/cross_model/challenge/plan/contexts_manifest.csv",
                             "confirmed_free_credit_usd": args.confirmed_free_credit_usd,
                             "stop_after_cost_usd": stop_after, "max_api_calls": calls,
                             "pilot_run": Path(args.pilot_run).name if args.pilot_run else None,
                             "pilot_cost_usd": pilot_cost, "total_cap_usd": TOTAL_CAP_USD}})
    print(f"created {run_dir}")
    st = runner.execute_run(run_dir)
    print(json.dumps(st, indent=2, default=str))
    return 0


def cmd_resume(args) -> int:
    why = _guard(args)
    if why:
        print(f"refusing: {why}")
        return 2
    from whose_memory_wins.experiments import runner
    patch_runner(runner)
    st = runner.execute_run(Path(args.run_dir))
    print(json.dumps(st, indent=2, default=str))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    for name in ("execute", "resume"):
        e = sub.add_parser(name)
        e.add_argument("--yes-real", action="store_true")
        e.add_argument("--user-authorized-challenge", action="store_true")
        e.add_argument("--confirmed-free-credit-usd", type=float)
        if name == "execute":
            e.add_argument("--pilot", action="store_true")
            e.add_argument("--pilot-run")
        else:
            e.add_argument("run_dir")
    args = ap.parse_args(argv)
    if args.cmd == "execute":
        return cmd_execute(args)
    if args.cmd == "resume":
        return cmd_resume(args)
    ap.print_help()
    return 2


if __name__ == "__main__":
    sys.exit(main())
