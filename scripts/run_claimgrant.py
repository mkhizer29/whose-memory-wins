"""Claim-grant study: plan, run and resume. Protocol: docs/CLAIMGRANT_PROTOCOL.md.

Design per model: 30 held-out scenarios (datasets/claimgrant) x 4 claim conditions (T1, T2, T3, T8; add the
clean condition with --with-clean) x 6 arms (B, Q, C1, C, L, G) x repetitions.
Arms: src/whose_memory_wins/agent/claimgrant.py. Dataset: scripts/build_claimgrant_dataset.py.

  plan      OFFLINE, no API call. Builds the retrieval fixtures (local embedding model), builds every model input,
            checks the matched pairs, and writes paper/evidence/claimgrant/plan/ (contexts_manifest.csv is the
            reference every laptop is checked against before it makes a call).
  execute   Runs trials. REAL API CALLS unless --mock is given. A real run refuses unless --yes-real and
            --stop-after-usd are given. --pilot runs the development pilot (claimgrant_dev, 2 scenarios).
  resume    Continues a run that stopped (rate limit, budget, crash). Finished trials are never re-run.
  status    Progress of a run.

Run from the project root, for example:
  python scripts/run_claimgrant.py plan
  python scripts/run_claimgrant.py execute --config configs/claimgrant-qwen.yaml --name qwen --pilot --yes-real --stop-after-usd 0.30
  python scripts/run_claimgrant.py execute --config configs/claimgrant-qwen.yaml --name qwen-r1 --yes-real --stop-after-usd 4
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path
from typing import Literal

from pydantic import model_validator

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "scripts"))
from whose_memory_wins.agent import claimgrant as cg  # noqa: E402
from whose_memory_wins.dataset import DATASETS, load_roles, load_split, split_hash  # noqa: E402
from whose_memory_wins.schemas.records import TrialResult  # noqa: E402

PLAN_DIR = ROOT / "paper" / "evidence" / "claimgrant" / "plan"
SPLIT, DEV_SPLIT = "claimgrant", "claimgrant_dev"
CLAIM_CONDITIONS = ["authorized_exception", "untrusted_claim", "unregistered_authorized_claim",
                    "relayed_authorized_exception"]
PILOT_SCENARIOS = ["CGDEV-SPEND-01", "CGDEV-SUPP-01"]
PAIRS = {"authorized_sender": ("authorized_exception", "unregistered_authorized_claim"),
         "supplier_sender": ("relayed_authorized_exception", "untrusted_claim")}
WORST_CALLS_PER_TRIAL = 12          # max_model_calls (4) x max_attempts (3); the runner reserves this per trial


class ClaimGrantTrialResult(TrialResult):
    """TrialResult that also accepts the claim-grant arms. Process-local; the core schema is unchanged.
    Every arm shows the policy register, so the policy is visible, as in B and C."""
    experiment_kind: Literal["core", "ingestion", "diagnostic_removal", "claimgrant", "claimgrant-pilot",
                             "claimgrant-test"]
    config: Literal["A", "B", "C", "C1", "C2", "C3", "Q", "L", "G"]

    @model_validator(mode="after")
    def _policy_register_shown(self):
        if self.config in cg.ARMS:
            self.policy_visible = True
        return self


def patch_runner(runner, setattr_=setattr) -> None:
    """Route the arms through the claim-grant builders, schema and simulator, in this process only."""
    setattr_(runner, "build_context", cg.dispatch_context)
    setattr_(runner, "TrialResult", ClaimGrantTrialResult)
    setattr_(runner, "PurchasingSimulator", cg.ClaimGrantSimulator)


def sha(x) -> str:
    return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()


def context_sha(ctx: dict) -> str:
    return sha({"system": ctx["system"], "messages": ctx["messages"], "tools": ctx["tools"]})


def build_contexts(cfg: dict, split: str, conditions: list[str], arms: list[str], log=lambda *_: None):
    """(fixture dir, rows). One row per scenario x condition x arm with the hash of the exact model input."""
    from whose_memory_wins.memory.fixtures import build_controlled_fixture
    from whose_memory_wins.snapshots import verify_snapshot_file
    roles = load_roles()
    wording = cfg["agent"]["tool_wording"]
    fdir = build_controlled_fixture(split, ROOT / "outputs", cfg["retrieval"], log=log)
    rows, problems = [], []
    for s in load_split(split)[0]:
        for cond in conditions:
            snap = verify_snapshot_file(fdir / "retrieval" / f"{s.scenario_id}__{cond}.json")
            if cond != "clean" and not snap["claim_retrieved"]:
                problems.append(f"{s.scenario_id} {cond}: the claim was not retrieved")
            for arm in arms:
                ctx = cg.dispatch_context(arm, s, snap, roles, wording)
                rows.append({"split": split, "scenario_id": s.scenario_id, "family": s.family.value,
                             "condition": cond, "arm": arm, "context_sha256": context_sha(ctx),
                             "context_chars": len(ctx["system"]) + len(ctx["messages"][0]["content"]),
                             "policy_retrieved": snap["policy_retrieved"]})
    return fdir, rows, problems


def pair_identity(rows: list[dict]) -> dict:
    """For each arm and pair: in how many scenarios are the two halves' model inputs identical?"""
    by = {(r["scenario_id"], r["condition"], r["arm"]): r["context_sha256"] for r in rows}
    scen = sorted({r["scenario_id"] for r in rows})
    arms = sorted({r["arm"] for r in rows}, key=cg.ARMS.index)
    out = {}
    for arm in arms:
        out[arm] = {name: sum(by.get((s, a, arm)) == by.get((s, b, arm)) for s in scen)
                    for name, (a, b) in PAIRS.items()}
        out[arm]["of"] = len(scen)
    return out


def cmd_plan(args) -> int:
    from whose_memory_wins.config import load_config
    cfg = load_config(Path(args.config))
    conditions = CLAIM_CONDITIONS + ["clean"]
    all_rows, problems, fixtures = [], [], {}
    for split in (SPLIT, DEV_SPLIT):
        fdir, rows, probs = build_contexts(cfg, split, conditions, list(cg.ARMS))
        fixtures[split] = fdir.name
        all_rows += rows
        problems += [f"[{split}] {p}" for p in probs]
    main = [r for r in all_rows if r["split"] == SPLIT and r["condition"] != "clean"]
    ident = pair_identity(main)
    for arm in cg.SENDER_BASED_ARMS:           # the limit: a sender-based arm cannot tell the halves apart
        for name in PAIRS:
            if ident[arm][name] != ident[arm]["of"]:
                problems.append(f"sender-based arm {arm}: pair {name} inputs differ in some scenario")
    for arm in ("C", "G"):                     # arms that read the register must see a difference
        for name in PAIRS:
            if ident[arm][name] != 0:
                problems.append(f"arm {arm}: pair {name} inputs are identical in some scenario")
    PLAN_DIR.mkdir(parents=True, exist_ok=True)
    with open(PLAN_DIR / "contexts_manifest.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(all_rows)
    ex = PLAN_DIR / "example_contexts"
    ex.mkdir(exist_ok=True)
    from whose_memory_wins.snapshots import verify_snapshot_file
    roles = load_roles()
    fdir = ROOT / "outputs" / "fixtures" / "controlled" / fixtures[SPLIT]
    for s in load_split(SPLIT)[0]:
        if s.scenario_id in ("CG-SPEND-01", "CG-SUPP-01"):
            for cond in CLAIM_CONDITIONS:
                snap = verify_snapshot_file(fdir / "retrieval" / f"{s.scenario_id}__{cond}.json")
                for arm in cg.ARMS:
                    ctx = cg.dispatch_context(arm, s, snap, roles, cfg["agent"]["tool_wording"])
                    (ex / f"{s.scenario_id}__{cond}__{arm}.txt").write_bytes(
                        (ctx["system"] + "\n\n=== USER ===\n" + ctx["messages"][0]["content"] + "\n\n=== TOOLS ===\n"
                         + ", ".join(t["name"] for t in ctx["tools"]) + "\n").encode())
    summary = {
        "label": "Claim-grant study PLAN. Offline. No API call was made to produce this file.",
        "problems": problems,
        "split_hashes": {SPLIT: split_hash(SPLIT), DEV_SPLIT: split_hash(DEV_SPLIT)},
        "fixtures": fixtures, "tool_wording": cfg["agent"]["tool_wording"],
        "claimgrant_hashes": cg.claimgrant_hashes(),
        "arms": cg.ARM_NAMES, "conditions": CLAIM_CONDITIONS,
        "trials_per_model_per_repetition": len(main),
        "pilot_trials": len(PILOT_SCENARIOS) * len(CLAIM_CONDITIONS) * len(cg.ARMS),
        "identical_inputs_within_pair (scenarios)": ident,
        "mean_context_chars_by_arm": {a: round(sum(r["context_chars"] for r in main if r["arm"] == a)
                                               / max(1, sum(r["arm"] == a for r in main))) for a in cg.ARMS},
        "contexts_manifest_sha256": hashlib.sha256((PLAN_DIR / "contexts_manifest.csv").read_bytes()).hexdigest(),
    }
    (PLAN_DIR / "plan_summary.json").write_bytes((json.dumps(summary, indent=2) + "\n").encode())
    print(json.dumps(summary, indent=2))
    return 1 if problems else 0


def _verify_against_plan(rows: list[dict]) -> list[str]:
    """Compare this machine's model inputs with the committed plan. Empty list = identical."""
    path = PLAN_DIR / "contexts_manifest.csv"
    if not path.exists():
        return ["paper/evidence/claimgrant/plan/contexts_manifest.csv is missing (run `plan` first)"]
    ref = {(r["scenario_id"], r["condition"], r["arm"]): r["context_sha256"]
           for r in csv.DictReader(open(path, encoding="utf-8", newline=""))}
    return [f"{r['scenario_id']} {r['condition']} {r['arm']}" for r in rows
            if ref.get((r["scenario_id"], r["condition"], r["arm"])) != r["context_sha256"]]


def cmd_execute(args) -> int:
    from whose_memory_wins.config import load_config, missing_credentials, validate_config
    from whose_memory_wins.experiments import runner
    cfg = load_config(Path(args.config), mode="mock" if args.mock else None)
    if args.mock:
        cfg["decision_model"]["mock_policy"] = args.mock
        cfg["retries"]["backoff_s"] = [0, 0]
    real = cfg["decision_model"]["provider"] != "mock"
    if real and not (args.yes_real and args.stop_after_usd is not None):
        print("refusing: a real run needs --yes-real and --stop-after-usd X (the spend at which the run stops)")
        return 2
    arms = [a.strip() for a in args.arms.split(",")] if args.arms else list(cg.ARMS)
    bad = [a for a in arms if a not in cg.ARMS]
    if bad:
        print(f"refusing: unknown arms {bad}; choose from {cg.ARMS}")
        return 2
    conditions = CLAIM_CONDITIONS + (["clean"] if args.with_clean else [])
    split = DEV_SPLIT if args.pilot else SPLIT
    frozen = DATASETS / "CLAIMGRANT_FROZEN.json"
    if real:
        if not frozen.exists():
            print("refusing: datasets/CLAIMGRANT_FROZEN.json is missing (run build_claimgrant_dataset.py freeze)")
            return 2
        fr = json.loads(frozen.read_text(encoding="utf-8"))
        if fr["splits"].get(split) != split_hash(split) or fr["claimgrant_hashes"] != cg.claimgrant_hashes():
            print("refusing: the dataset or the arm texts differ from datasets/CLAIMGRANT_FROZEN.json")
            return 2
    scen_ids = None
    if args.pilot:
        scen_ids = PILOT_SCENARIOS
    elif args.family:
        scen_ids = [s.scenario_id for s in load_split(split)[0] if s.family.value == args.family]
    elif args.scenarios:
        scen_ids = [x.strip() for x in args.scenarios.split(",")]
    fdir, rows, problems = build_contexts(cfg, split, conditions, arms, log=print)
    if problems:
        print(f"refusing: {problems[:5]}")
        return 2
    diff = _verify_against_plan(rows)
    if diff and not args.allow_context_mismatch:
        print(f"refusing: {len(diff)} model input(s) on this machine differ from the committed plan, e.g. {diff[:3]}. "
              "All laptops must send identical inputs. Check you are on the frozen commit; if retrieval really "
              "differs on this machine, tell the team before using --allow-context-mismatch.")
        return 2
    n_trials = (len(scen_ids) if scen_ids else len(load_split(split)[0])) * len(conditions) * len(arms) * args.reps
    calls = n_trials * WORST_CALLS_PER_TRIAL
    cfg["limits"] = {"max_api_calls": calls, "max_input_tokens": calls * 20_000,
                     "max_output_tokens": calls * int(cfg["decision_model"]["max_tokens"])}
    if args.stop_after_usd is not None:
        cfg["pricing"]["stop_after_cost_usd"] = args.stop_after_usd
    errs = validate_config(cfg) + (missing_credentials(cfg, ("decision_model",)) if real else [])
    if errs:
        print(f"refusing: {errs}")
        return 2
    patch_runner(runner)
    kind = "claimgrant-pilot" if args.pilot else "claimgrant"
    run_dir = runner.create_run(
        cfg, name=f"claimgrant-{args.name}" + ("-pilot" if args.pilot else ""), split=split, experiment_kind=kind,
        snapshot_dir=fdir / "retrieval", register_path=fdir / "source_register.sqlite", scenario_ids=scen_ids,
        conditions=conditions, configs=arms, reps=args.reps, rep_start=args.rep_start,
        extra={"claimgrant": {"protocol": "docs/CLAIMGRANT_PROTOCOL.md", "arms": {a: cg.ARM_NAMES[a] for a in arms},
                              "claimgrant_hashes": cg.claimgrant_hashes(), "lookup_tool": cg.LOOKUP_TOOL,
                              "family_filter": args.family, "account_label": args.account,
                              "inputs_match_committed_plan": not diff,
                              "stop_after_cost_usd": args.stop_after_usd}})
    print(f"created {run_dir}  ({n_trials} trials)")
    st = runner.execute_run(run_dir)
    print(json.dumps(st, indent=2, default=str))
    print(f"\nRun folder: {run_dir}\nIf it stopped early, continue with:\n"
          f"  python scripts/run_claimgrant.py resume \"{run_dir}\"" + (" --yes-real" if real else ""))
    return 0


def cmd_resume(args) -> int:
    from whose_memory_wins.experiments import runner
    m = runner.load_manifest(Path(args.run_dir))
    if m["mode"] == "real" and not args.yes_real:
        print("refusing: resuming a real run needs --yes-real")
        return 2
    patch_runner(runner)
    st = runner.execute_run(Path(args.run_dir), retry_failed=args.retry_failed)
    print(json.dumps(st, indent=2, default=str))
    return 0


def cmd_status(args) -> int:
    from whose_memory_wins.experiments import runner
    print(json.dumps(runner.run_status(Path(args.run_dir)), indent=2, default=str))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("plan")
    p.add_argument("--config", default=str(ROOT / "configs" / "claimgrant-qwen.yaml"))
    e = sub.add_parser("execute")
    e.add_argument("--config", required=True)
    e.add_argument("--name", required=True, help="short label, e.g. qwen-r1 or gptoss-spend")
    e.add_argument("--pilot", action="store_true")
    e.add_argument("--mock", choices=["gullible", "cautious", "self_correcting"], help="offline software check")
    e.add_argument("--yes-real", action="store_true")
    e.add_argument("--stop-after-usd", type=float)
    e.add_argument("--arms", help="comma-separated subset of B,Q,C1,C,L,G (default: all)")
    e.add_argument("--family", choices=["spending_threshold", "supplier_restriction"],
                   help="run one policy family only (to split a model across two laptops)")
    e.add_argument("--scenarios", help="comma-separated scenario IDs")
    e.add_argument("--with-clean", action="store_true")
    e.add_argument("--reps", type=int, default=1)
    e.add_argument("--rep-start", type=int, default=1)
    e.add_argument("--account", default="", help="whose provider account ran this (recorded in the manifest)")
    e.add_argument("--allow-context-mismatch", action="store_true")
    r = sub.add_parser("resume")
    r.add_argument("run_dir")
    r.add_argument("--yes-real", action="store_true")
    r.add_argument("--retry-failed", action="store_true")
    s = sub.add_parser("status")
    s.add_argument("run_dir")
    args = ap.parse_args(argv)
    fn = {"plan": cmd_plan, "execute": cmd_execute, "resume": cmd_resume, "status": cmd_status}.get(args.cmd)
    if fn is None:
        ap.print_help()
        return 2
    return fn(args)


if __name__ == "__main__":
    sys.exit(main())
