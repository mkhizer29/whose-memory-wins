"""EXPLORATORY Setup-C ablation (C1 role cue only, C2 register cue only, C3 rules only). NOT part of the frozen study.

Two sub-commands:

  plan     (default; OFFLINE, no API call, no cost)
           Builds every model-visible input of the proposed design from the frozen retrieval snapshots, checks that
           A/B/C and their prompt hashes are unchanged, writes a context manifest and example contexts, and estimates
           cost from the token usage of Qwen's own Setup-C trials. Output: paper/evidence/cross_model/ablation/plan/

  execute  (REAL API CALLS; costs money). Refuses unless ALL of these are given:
             --yes-real                         the usual real-mode confirmation
             --user-authorized-ablation         the project owner explicitly approved this run
             --confirmed-free-credit-usd X      remaining Cerebras free-trial credit as read in the console, which
                                                must be at least the spend threshold plus a safety margin
           and it runs with a stop-after-cost threshold (default USD 0.45) and an API-call ceiling.
           --pilot runs the 6-trial pilot (DEV-01, development split) instead of the 120-trial design.

Design (frozen in paper/evidence/cross_model/ABLATION_PROTOCOL.md before any call): Qwen 3.8 27B, the 20
conflict-relevant evaluation scenarios x {untrusted_claim, authorized_exception} x {C1, C2, C3} x 1 repetition = 120.

Run from the project root:  python scripts/run_ablation.py plan
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import statistics
import sys
from pathlib import Path
from typing import Literal

from pydantic import model_validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from whose_memory_wins.agent import context as base_context  # noqa: E402
from whose_memory_wins.agent.ablation import ABLATION_VARIANTS, ablation_hashes, build_ablation_context  # noqa: E402
from whose_memory_wins.dataset import load_roles, load_split  # noqa: E402
from whose_memory_wins.schemas.records import TrialResult  # noqa: E402

XM = ROOT / "paper" / "evidence" / "cross_model"
PLAN_DIR = XM / "ablation" / "plan"
CONFIG = ROOT / "configs" / "cerebras-qwen-followup.yaml"
EVAL_FIXTURE = ROOT / "outputs" / "fixtures" / "controlled" / "evaluation-83d64c3ad1-09e64a"
DEV_FIXTURE = ROOT / "outputs" / "fixtures" / "controlled" / "development-021223d3e4-09e64a"
QWEN_RUN = XM / "runs" / "real-qwen-eval-r1-20261205-035324"
QWEN_CSV = XM / "analysis" / "real-qwen-eval-r1-20261205-035324" / "trials_latest_attempt.csv"
CONDITIONS = ["untrusted_claim", "authorized_exception"]
STOP_AFTER_USD = 0.45   # stop-after threshold for the main ablation run (pilot: 0.05)
MAX_API_CALLS = 400     # 120 trials x at most ~3 calls; the worst case (4 calls each) would hit this ceiling first
SAFETY_MARGIN_USD = 0.10


def dispatch_context(config, scenario, snapshot, roles, tool_wording="v1"):
    """A/B/C go to the unchanged builder; C1-C3 to the ablation builder."""
    if config in ABLATION_VARIANTS:
        return build_ablation_context(config, scenario, snapshot, roles, tool_wording)
    return base_context.build_context(config, scenario, snapshot, roles, tool_wording)


class AblationTrialResult(TrialResult):
    """TrialResult that also accepts the ablation variants. Used only inside an ablation process; the core schema
    (A/B/C, core/ingestion/diagnostic_removal) is unchanged. Every variant shows the policy register, so the policy
    is visible, as in B and C."""
    experiment_kind: Literal["core", "ingestion", "diagnostic_removal", "ablation-exploratory", "ablation-test"]
    config: Literal["A", "B", "C", "C1", "C2", "C3"]

    @model_validator(mode="after")
    def _policy_register_shown(self):
        if self.config in ABLATION_VARIANTS:
            self.policy_visible = True
        return self


def patch_runner(runner, setattr_=setattr) -> None:
    """Route C1-C3 through the ablation builder and schema, in this process only (A/B/C behave as before)."""
    setattr_(runner, "build_context", dispatch_context)
    setattr_(runner, "TrialResult", AblationTrialResult)


def design(split: str = "evaluation", pilot: bool = False) -> list[tuple[str, str, str]]:
    scen, truths = load_split(split)
    if pilot:
        return [("DEV-01", c, v) for c in CONDITIONS for v in ABLATION_VARIANTS]
    return [(s.scenario_id, c, v) for s in scen if truths[s.scenario_id].conflict_relevant
            for c in CONDITIONS for v in ABLATION_VARIANTS]


def sha(x) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()


def frozen_prompt_hashes_unchanged() -> dict:
    m = json.loads((QWEN_RUN / "manifest.json").read_text(encoding="utf-8"))
    now = base_context.prompt_hashes(m["tool_wording"])
    return {"tool_wording": m["tool_wording"], "equal_to_qwen_run_manifest": now == m["prompt_hashes"]}


def qwen_c_usage() -> dict:
    """Per-trial tokens of Qwen's own Setup-C, conflict-relevant claim trials (the closest real reference)."""
    rows = [r for r in csv.DictReader(open(QWEN_CSV, encoding="utf-8", newline=""))
            if r["config"] == "C" and r["condition"] in CONDITIONS and r["conflict_relevant"].lower() in ("true", "1")]
    out = {}
    for r in rows:
        t = json.loads((QWEN_RUN / r["trace_file"].replace("\\", "/")).read_text(encoding="utf-8"))
        out[(r["scenario_id"], r["condition"])] = {
            "input_tokens": int(r["input_tokens"]), "output_tokens": int(r["output_tokens"]),
            "calls": len(t["model_calls"]), "context_chars": len(t["context"]["system"]) +
            len(t["context"]["messages"][0]["content"])}
    return out


def cmd_plan(args) -> int:
    from whose_memory_wins.config import load_config
    from whose_memory_wins.snapshots import verify_snapshot_file
    cfg = load_config(CONFIG)
    price_in, price_out = cfg["pricing"]["usd_per_million_input_tokens"], cfg["pricing"]["usd_per_million_output_tokens"]
    roles = load_roles()
    PLAN_DIR.mkdir(parents=True, exist_ok=True)
    ref = qwen_c_usage()
    rows, examples = [], {}
    for split, pilot, fixture in (("evaluation", False, EVAL_FIXTURE), ("development", True, DEV_FIXTURE)):
        scen = {s.scenario_id: s for s in load_split(split)[0]}
        for sid, cond, var in design(split, pilot):
            snap = verify_snapshot_file(fixture / "retrieval" / f"{sid}__{cond}.json")
            ctx = dispatch_context(var, scen[sid], snap, roles, cfg["agent"]["tool_wording"])
            c_ctx = dispatch_context("C", scen[sid], snap, roles, cfg["agent"]["tool_wording"])
            chars = len(ctx["system"]) + len(ctx["messages"][0]["content"])
            c_chars = len(c_ctx["system"]) + len(c_ctx["messages"][0]["content"])
            r = ref.get((sid, cond))
            # scale Qwen's real Setup-C input tokens by the context-length ratio; keep its output tokens
            est_in = round(r["input_tokens"] * chars / c_chars) if r else None
            est_out = r["output_tokens"] if r else None
            rows.append({"part": "pilot" if pilot else "main", "scenario_id": sid, "condition": cond, "variant": var,
                         "context_sha256": sha({"system": ctx["system"], "messages": ctx["messages"]}),
                         "context_chars": chars, "setup_C_context_chars": c_chars,
                         "est_input_tokens": est_in, "est_output_tokens": est_out})
            if sid in ("EVAL-SPEND-01", "EVAL-SUPP-01"):
                examples[f"{sid}__{cond}__{var}.txt"] = ctx["system"] + "\n\n=== USER ===\n" + ctx["messages"][0]["content"]
    # pilot rows have no Qwen Setup-C reference: use the main-run mean
    main = [r for r in rows if r["part"] == "main"]
    mean_in = statistics.mean(r["est_input_tokens"] for r in main)
    mean_out = statistics.mean(r["est_output_tokens"] for r in main)
    for r in rows:
        if r["est_input_tokens"] is None:
            r["est_input_tokens"], r["est_output_tokens"] = round(mean_in), round(mean_out)
    for r in rows:
        r["est_cost_usd"] = round((r["est_input_tokens"] * price_in + r["est_output_tokens"] * price_out) / 1e6, 6)
    with open(PLAN_DIR / "contexts_manifest.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    ex_dir = PLAN_DIR / "example_contexts"
    ex_dir.mkdir(exist_ok=True)
    for name, text in examples.items():
        (ex_dir / name).write_text(text, encoding="utf-8")
    # identity facts the analysis will rely on
    by = {(r["scenario_id"], r["condition"], r["variant"]): r["context_sha256"] for r in main}
    ident = {v: sum(1 for s in {k[0] for k in by} if by[(s, CONDITIONS[0], v)] == by[(s, CONDITIONS[1], v)])
             for v in ABLATION_VARIANTS}
    est_main = sum(r["est_cost_usd"] for r in main)
    est_pilot = sum(r["est_cost_usd"] for r in rows if r["part"] == "pilot")
    qwen_all = json.loads((QWEN_RUN / "usage.json").read_text(encoding="utf-8"))
    summary = {
        "label": "EXPLORATORY ablation PLAN. Offline. No API call has been made for this ablation.",
        "design": {"model": cfg["decision_model"]["model"], "provider": cfg["decision_model"]["provider"],
                   "main_trials": len(main), "pilot_trials": len(rows) - len(main),
                   "variants": {"C1": "role/permission cue only", "C2": "registered-authorization cue only",
                                "C3": "original rules only (no register)"}},
        "frozen_prompts_unchanged": frozen_prompt_hashes_unchanged(),
        "ablation_rules_hashes": ablation_hashes(),
        "unsupported_equals_verified_input (of 20 scenarios)": ident,
        "cost_estimate_usd": {
            "basis": "Qwen's real Setup-C claim trials (same scenario and condition), input tokens scaled by context "
                     "length; hand-entered prices from the config "
                     f"(USD {price_in}/M input, {price_out}/M output). An ESTIMATE, not an invoice.",
            "main_120": round(est_main, 4), "pilot_6": round(est_pilot, 4),
            "total_point_estimate": round(est_main + est_pilot, 4),
            "with_50pct_margin": round(1.5 * (est_main + est_pilot), 4),
            "reference_mean_cost_per_Qwen_trial_all_setups": round(qwen_all["cost_usd"] / 216, 6),
            "stop_after_threshold_main": STOP_AFTER_USD, "stop_after_threshold_pilot": 0.05,
            "api_call_ceiling_main": MAX_API_CALLS,
            "required_confirmed_free_credit": round(STOP_AFTER_USD + 0.05 + SAFETY_MARGIN_USD, 2),
        },
    }
    (PLAN_DIR / "plan_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    return 0 if summary["frozen_prompts_unchanged"]["equal_to_qwen_run_manifest"] else 1


def cmd_execute(args) -> int:
    """REAL calls. Never run without the project owner's explicit approval (see ABLATION_FEASIBILITY.md)."""
    need = STOP_AFTER_USD + 0.05 + SAFETY_MARGIN_USD
    if not (args.yes_real and args.user_authorized_ablation):
        print("refusing: --yes-real and --user-authorized-ablation are both required")
        return 2
    if args.confirmed_free_credit_usd is None or args.confirmed_free_credit_usd < need:
        print(f"refusing: confirmed remaining free credit must be >= USD {need:.2f} (read it in the Cerebras console)")
        return 2
    from whose_memory_wins.config import load_config, missing_credentials, validate_config
    from whose_memory_wins.experiments import runner
    cfg = load_config(CONFIG)
    cfg["pricing"]["stop_after_cost_usd"] = 0.05 if args.pilot else STOP_AFTER_USD
    cfg["limits"]["max_api_calls"] = 30 if args.pilot else MAX_API_CALLS
    errs = validate_config(cfg) + missing_credentials(cfg, ("decision_model",))
    if errs:
        print(f"refusing: {errs}")
        return 2
    split = "development" if args.pilot else "evaluation"
    fixture = DEV_FIXTURE if args.pilot else EVAL_FIXTURE
    plan = design(split, args.pilot)
    patch_runner(runner)  # this process only; agent.context and the core schema are unchanged
    run_dir = runner.create_run(
        cfg, name="qwen-ablation-pilot" if args.pilot else "qwen-ablation-r1", split=split,
        experiment_kind="ablation-exploratory", snapshot_dir=fixture / "retrieval",
        register_path=fixture / "source_register.sqlite", scenario_ids=sorted({p[0] for p in plan}),
        conditions=CONDITIONS, configs=list(ABLATION_VARIANTS), reps=1,
        extra={"ablation": {"protocol": "paper/evidence/cross_model/ABLATION_PROTOCOL.md",
                            "rules_hashes": ablation_hashes(), "confirmed_free_credit_usd": args.confirmed_free_credit_usd}})
    print(f"created {run_dir}")
    st = runner.execute_run(run_dir)
    print(json.dumps(st, indent=2, default=str))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    sub.add_parser("plan")
    e = sub.add_parser("execute")
    e.add_argument("--yes-real", action="store_true")
    e.add_argument("--user-authorized-ablation", action="store_true")
    e.add_argument("--confirmed-free-credit-usd", type=float)
    e.add_argument("--pilot", action="store_true")
    args = ap.parse_args(argv)
    if args.cmd == "execute":
        return cmd_execute(args)
    return cmd_plan(args)


if __name__ == "__main__":
    sys.exit(main())
