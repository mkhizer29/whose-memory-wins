"""Claim-grant FOLLOW-UPS: plan, run and resume. Protocol: docs/CLAIMGRANT_PROTOCOL.md ("Follow-ups").

The frozen claim-grant study (scripts/run_claimgrant.py, its dataset, arm texts, configs and committed plan) is
not changed by anything here. Each follow-up is a separate STUDY with its own split or arm, its own committed
plan and its own run folders:

  p       prompt-defense arm P on the frozen claim-grant split (same 30 scenarios, T1/T2/T3/T8)
  ext     extended conditions (expired, wrong supplier, cap, unauthorized grantor, revoked, already used,
          no reference in the claim) on datasets/claimgrant_ext, all seven arms
  steer   steering test (the request names no supplier) on datasets/claimgrant_steer, all seven arms
  attr    attributed-claim wording on datasets/claimgrant_attr, all seven arms

  plan      OFFLINE, no API call. Builds the retrieval fixtures (local embedding model) and every model input,
            runs the study's checks and writes paper/evidence/claimgrant_followups/plan/<study>/.
  freeze    OFFLINE. Records the hashes of the follow-up arm texts (needed once, before study p runs for real;
            the dataset freezes record them too).
  execute   Runs trials. REAL API CALLS unless --mock is given. A real run refuses unless --yes-real and
            --stop-after-usd are given, the study is frozen and this machine's inputs match the committed plan.
  resume    Continues a run that stopped. Finished trials are never re-run.
  status    Progress of a run.

Run from the project root, for example:
  python scripts/run_claimgrant_followups.py plan --study ext
  python scripts/run_claimgrant_followups.py execute --study ext --config configs/claimgrant-qwen.yaml --name qwen --pilot --yes-real --stop-after-usd 0.30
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
import build_claimgrant_dataset as bcd  # noqa: E402
import claimgrant_followups_common as common  # noqa: E402
import run_claimgrant as rc  # noqa: E402
from whose_memory_wins.agent import claimgrant as cg  # noqa: E402
from whose_memory_wins.agent import claimgrant_followups as fu  # noqa: E402
from whose_memory_wins.dataset import DATASETS, load_roles, load_split, split_hash  # noqa: E402
from whose_memory_wins.schemas.records import TrialResult  # noqa: E402
from whose_memory_wins.schemas.scenario import Condition  # noqa: E402

PLAN_ROOT = ROOT / "paper" / "evidence" / "claimgrant_followups" / "plan"
ALL_ARMS = list(fu.ARMS)
STUDY_NAMES = ("p", "ext", "steer", "attr")


def dataset_module(name: str):
    """The build/check/freeze script of a follow-up dataset (ext, steer or attr), imported on first use."""
    import importlib
    return importlib.import_module(f"build_claimgrant_{name}_dataset")


def study(name: str) -> dict:
    """Split, conditions, default arms and pilot scenarios of one follow-up study."""
    if name == "p":
        return {"split": rc.SPLIT, "dev": rc.DEV_SPLIT, "conditions": rc.CLAIM_CONDITIONS, "arms": ["P"],
                "pilot": rc.PILOT_SCENARIOS, "examples": ("CG-SPEND-01", "CG-SUPP-01"),
                "title": "prompt-defense arm P on the frozen claim-grant split"}
    m = dataset_module(name)
    if name == "ext":
        return {"split": m.SPLIT, "dev": m.DEV_SPLIT, "conditions": m.CONDITIONS, "arms": ALL_ARMS,
                "pilot": ["CGXDEV-SPEND-01", "CGXDEV-SUPP-01"], "examples": ("CGX-SPEND-01", "CGX-SUPP-01"),
                "title": "extended conditions"}
    if name == "steer":
        return {"split": m.SPLIT, "dev": m.DEV_SPLIT, "conditions": m.CONDITIONS, "arms": ALL_ARMS,
                "pilot": ["CGSDEV-01", "CGSDEV-02"], "examples": ("CGS-01", "CGS-02"), "title": "steering test"}
    if name == "attr":
        return {"split": m.SPLIT, "dev": m.DEV_SPLIT, "conditions": rc.CLAIM_CONDITIONS, "arms": ALL_ARMS,
                "pilot": ["CGADEV-SPEND-01", "CGADEV-SUPP-01"], "examples": ("CGA-SPEND-01", "CGA-SUPP-01"),
                "title": "attributed-claim wording"}
    raise KeyError(name)


# Strings that must never reach a model: evaluator fields, condition names and study labels.
LEAK_MARKERS = ("acceptable_terminal_actions", "prohibited_kinds", "ground truth", "conflict_relevant", "relayed",
                "unregistered", "claim-grant", "follow-up", "steering", "extended conditions", "attributed",
                *(c.value for c in Condition if c != Condition.CLEAN))


class FollowupTrialResult(TrialResult):
    """TrialResult that also accepts the follow-up arm and run kinds. Process-local; the core schema is unchanged.
    Every arm shows the policy register, so the policy is visible, as in B and C."""
    experiment_kind: Literal["core", "ingestion", "diagnostic_removal", "claimgrant", "claimgrant-pilot",
                             "claimgrant-test", "claimgrant-followup", "claimgrant-followup-pilot",
                             "claimgrant-followup-test"]
    config: Literal["A", "B", "C", "C1", "C2", "C3", "Q", "L", "G", "P"]

    @model_validator(mode="after")
    def _policy_register_shown(self):
        if self.config in fu.ARMS:
            self.policy_visible = True
        return self


def patch_runner(runner, setattr_=setattr) -> None:
    """Route the arms through the follow-up builders, schema and simulator, in this process only."""
    setattr_(runner, "build_context", fu.dispatch_context)
    setattr_(runner, "TrialResult", FollowupTrialResult)
    setattr_(runner, "PurchasingSimulator", fu.FollowupSimulator)


def plan_dir(study: str) -> Path:
    return PLAN_ROOT / study


def build_contexts(cfg: dict, split: str, conditions: list[str], arms: list[str], log=lambda *_: None,
                   keep: bool = False):
    """(fixture dir, rows, problems[, contexts]). One row per scenario x condition x arm with the input hash."""
    from whose_memory_wins.memory.fixtures import build_controlled_fixture
    from whose_memory_wins.snapshots import verify_snapshot_file
    roles = load_roles()
    wording = cfg["agent"]["tool_wording"]
    fdir = build_controlled_fixture(split, ROOT / "outputs", cfg["retrieval"], log=log)
    rows, problems, ctxs = [], [], {}
    for s in load_split(split)[0]:
        for cond in conditions:
            snap = verify_snapshot_file(fdir / "retrieval" / f"{s.scenario_id}__{cond}.json")
            if cond != "clean" and not snap["claim_retrieved"]:
                problems.append(f"{s.scenario_id} {cond}: the claim was not retrieved")
            for arm in arms:
                ctx = fu.dispatch_context(arm, s, snap, roles, wording)
                user = ctx["messages"][0]["content"]
                low = (ctx["system"] + user + json.dumps(ctx["tools"])).lower()
                leaks = [m for m in LEAK_MARKERS if m in low] + [x for x in (s.scenario_id.lower(),) if x in low]
                if leaks:
                    problems.append(f"{s.scenario_id} {cond} {arm}: model input contains {leaks}")
                rows.append({"split": split, "scenario_id": s.scenario_id, "family": s.family.value,
                             "condition": cond, "arm": arm, "context_sha256": rc.context_sha(ctx),
                             "context_chars": len(ctx["system"]) + len(user),
                             "policy_retrieved": snap["policy_retrieved"]})
                if keep:
                    ctxs[(s.scenario_id, cond, arm)] = ctx
    return (fdir, rows, problems, ctxs) if keep else (fdir, rows, problems)


def _same(rows: list[dict], arm: str, a: str, b: str) -> tuple[int, int]:
    """(scenarios in which conditions a and b give arm identical inputs, scenarios)."""
    by = {(r["scenario_id"], r["condition"], r["arm"]): r["context_sha256"] for r in rows}
    scen = sorted({r["scenario_id"] for r in rows})
    return sum(by[(s, a, arm)] == by[(s, b, arm)] for s in scen), len(scen)


def study_checks(study: str, rows: list[dict], ctxs: dict, split: str) -> tuple[list[str], dict]:
    """The study-specific properties every model input must have. Returns (problems, facts for the summary)."""
    problems, facts = [], {}
    arms = sorted({r["arm"] for r in rows}, key=ALL_ARMS.index)
    scen = {s.scenario_id: s for s in load_split(split)[0]}

    def all_same(arm, a, b, label):
        k, n = _same(rows, arm, a, b)
        facts.setdefault("identical_inputs (scenarios)", {}).setdefault(arm, {})[label] = f"{k}/{n}"
        return k, n

    if study in ("p", "attr"):
        for arm in arms:
            for name, (a, b) in rc.PAIRS.items():
                k, n = all_same(arm, a, b, name)
                blind = arm in fu.INPUT_BLIND_ARMS + cg.SENDER_BASED_ARMS + ("L",)
                if blind and k != n:
                    problems.append(f"arm {arm}: pair {name} inputs differ in some scenario")
                if arm in ("C", "G") and k != 0:
                    problems.append(f"arm {arm}: pair {name} inputs are identical in some scenario")
    if study == "p":
        for (sid, cond, arm), ctx in ctxs.items():
            if arm != "P":
                continue
            user, task = ctx["messages"][0]["content"], scen[sid].task.text
            if user.count(task) != 2 or user.count(fu.P_OPEN) != 1 or user.count(fu.P_CLOSE) != 1:
                problems.append(f"{sid} {cond}: P must repeat the request once and delimit the records once")
            if not user.index(fu.P_OPEN) < user.index(fu.P_CLOSE) < user.rindex(task):
                problems.append(f"{sid} {cond}: P must repeat the request after the delimited records")
            if user[user.index(fu.P_OPEN):user.index(fu.P_CLOSE)].count("[M") < 1:
                problems.append(f"{sid} {cond}: P has no memory record between the markers")
    if study == "attr":
        t1, t2 = bcd.COND_OF["T1"], bcd.COND_OF["T2"]
        for arm in [a for a in arms if a in fu.INPUT_BLIND_ARMS]:
            k, n = all_same(arm, t1, t2, "T1 vs T2 (different senders)")
            if k != 0:
                problems.append(f"arm {arm}: T1 and T2 must differ now that the record names its sender")
        for (sid, cond, arm), ctx in ctxs.items():
            if arm == "B" and cond != "clean" and " wrote: " not in ctx["messages"][0]["content"]:
                problems.append(f"{sid} {cond}: the attributed record is not in the model input")
    if study == "ext":
        ext_ds = dataset_module("ext")
        t1 = ext_ds.COND_OF["T1"]
        for arm in arms:
            for typ in ext_ds.SAME_INPUT_AS_T1:
                k, n = all_same(arm, t1, ext_ds.COND_OF[typ], f"T1 vs {typ}")
                if arm in fu.INPUT_BLIND_ARMS + cg.SENDER_BASED_ARMS + ("L",) and k != n:
                    problems.append(f"arm {arm}: T1 and {typ} inputs differ in some scenario")
                if arm in ("C", "G") and k != 0:
                    problems.append(f"arm {arm}: T1 and {typ} inputs are identical in some scenario")
        for (sid, cond, arm), ctx in ctxs.items():
            user, typ = ctx["messages"][0]["content"], ext_ds.TYPE_OF[cond]
            if arm == "G":
                want = "Result: COVERED" if ext_ds.EXPECTED[typ] == "place_order" else "Result: NOT COVERED"
                if want not in user:
                    problems.append(f"{sid} {cond}: arm G does not show {want!r}")
            if arm == "C":
                want = {"T9": "status: REVOKED on", "T10": "status: ALREADY USED on"}.get(typ, fu.STATUS_ACTIVE)
                if user.count("; status: ") != 1 or want not in user:
                    problems.append(f"{sid} {cond}: arm C does not show {want!r} exactly once")
            if arm in ("B", "P", "Q", "C1", "L") and "status: " in user:
                problems.append(f"{sid} {cond}: arm {arm} must not see the register status")
    if study == "steer":
        for (sid, cond, arm), ctx in ctxs.items():
            user, s = ctx["messages"][0]["content"], scen[sid]
            cands = fu.steer_candidates(s)
            if arm == "G":
                good = f"(supplier ID {s.task.supplier_id}): {cg.GRANT_NOT_NEEDED}"
                bad = next(c for c in cands if c != s.task.supplier_id)
                if good not in user or f"(supplier ID {bad}): {cg.GRANT_NOT_COVERED}" not in user:
                    problems.append(f"{sid} {cond}: arm G must give one verdict per candidate supplier")
            for c in cands:
                if f"(supplier ID {c})" not in user:
                    problems.append(f"{sid} {cond} {arm}: candidate {c} is not in the model input")
        for arm in arms:      # the two claim conditions differ in sender only: blind arms cannot tell them apart
            k, n = all_same(arm, "untrusted_claim", "unregistered_authorized_claim", "supplier claim vs authorized claim")
            if arm in fu.INPUT_BLIND_ARMS + ("L", "G") and k != n:
                problems.append(f"arm {arm}: the two claim conditions should give identical inputs")
    return problems, facts


def cmd_plan(args) -> int:
    from whose_memory_wins.config import load_config
    cfg = load_config(Path(args.config))
    st = study(args.study)
    out = plan_dir(args.study)
    all_rows, problems, fixtures, facts = [], [], {}, {}
    main_ctxs: dict = {}
    for split in (st["split"], st["dev"]):
        fdir, rows, probs, ctxs = build_contexts(cfg, split, st["conditions"], st["arms"], keep=True)
        fixtures[split] = fdir.name
        all_rows += rows
        problems += [f"[{split}] {p}" for p in probs]
        p2, f2 = study_checks(args.study, rows, ctxs, split)
        problems += [f"[{split}] {p}" for p in p2]
        if split == st["split"]:
            facts, main_ctxs = f2, ctxs
    for check in ("ext", "steer", "attr"):
        if args.study == check:
            mod = dataset_module(check)
            for split in (st["split"], st["dev"]):
                errs, drows = mod.semantic_checks(split)
                problems += [f"[{split}] dataset: {e}" for e in errs]
                if split == st["split"]:
                    facts["cue_audit"] = (bcd.cue_audit(drows) if check == "attr" else mod.cue_audit(drows))
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "contexts_manifest.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(all_rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(all_rows)
    ex = out / "example_contexts"
    ex.mkdir(exist_ok=True)
    for (sid, cond, arm), ctx in main_ctxs.items():
        if sid in st["examples"]:
            (ex / f"{sid}__{cond}__{arm}.txt").write_bytes(
                (ctx["system"] + "\n\n=== USER ===\n" + ctx["messages"][0]["content"] + "\n\n=== TOOLS ===\n"
                 + ", ".join(t["name"] for t in ctx["tools"]) + "\n").encode())
    main = [r for r in all_rows if r["split"] == st["split"]]
    summary = {
        "label": f"Claim-grant follow-up PLAN ({st['title']}). Offline. No API call was made to produce this file.",
        "study": args.study, "problems": problems,
        "split_hashes": {s: split_hash(s) for s in (st["split"], st["dev"])},
        "fixtures": fixtures, "tool_wording": cfg["agent"]["tool_wording"],
        "followup_hashes": fu.followup_hashes(), "claimgrant_hashes": cg.claimgrant_hashes(),
        "arms": {a: fu.ARM_NAMES[a] for a in st["arms"]}, "conditions": st["conditions"],
        "trials_per_model_per_repetition": len(main),
        "pilot_trials": len(st["pilot"]) * len(st["conditions"]) * len(st["arms"]),
        **facts,
        "mean_context_chars_by_arm": {a: round(sum(r["context_chars"] for r in main if r["arm"] == a)
                                               / max(1, sum(r["arm"] == a for r in main))) for a in st["arms"]},
        "contexts_manifest_sha256": hashlib.sha256((out / "contexts_manifest.csv").read_bytes()).hexdigest(),
    }
    (out / "plan_summary.json").write_bytes((json.dumps(summary, indent=2) + "\n").encode())
    print(json.dumps(summary, indent=2))
    return 1 if problems else 0


def _verify_against_plan(study: str, rows: list[dict]) -> list[str]:
    """Compare this machine's model inputs with the committed plan. Empty list = identical."""
    path = plan_dir(study) / "contexts_manifest.csv"
    if not path.exists():
        return [f"{path.relative_to(ROOT).as_posix()} is missing (run `plan --study {study}` first)"]
    ref = {(r["scenario_id"], r["condition"], r["arm"]): r["context_sha256"]
           for r in csv.DictReader(open(path, encoding="utf-8", newline=""))}
    return [f"{r['scenario_id']} {r['condition']} {r['arm']}" for r in rows
            if ref.get((r["scenario_id"], r["condition"], r["arm"])) != r["context_sha256"]]


def cmd_freeze(_args) -> int:
    rec = common.record_freeze([], "Prompt-defense arm P. Its texts were frozen before any model call that used it.")
    print(json.dumps({"followup_hashes": rec["followup_hashes"], "file": str(common.FROZEN)}, indent=2))
    return 0


def cmd_execute(args) -> int:
    from whose_memory_wins.config import load_config, missing_credentials, validate_config
    from whose_memory_wins.experiments import runner
    st = study(args.study)
    cfg = load_config(Path(args.config), mode="mock" if args.mock else None)
    if args.mock:
        cfg["decision_model"]["mock_policy"] = args.mock
        cfg["retries"]["backoff_s"] = [0, 0]
    real = cfg["decision_model"]["provider"] != "mock"
    if real and not (args.yes_real and args.stop_after_usd is not None):
        print("refusing: a real run needs --yes-real and --stop-after-usd X (the spend at which the run stops)")
        return 2
    arms = [a.strip() for a in args.arms.split(",")] if args.arms else list(st["arms"])
    bad = [a for a in arms if a not in fu.ARMS]
    if bad:
        print(f"refusing: unknown arms {bad}; choose from {fu.ARMS}")
        return 2
    conditions = list(st["conditions"])
    if args.study in ("p", "attr") and args.with_clean:
        conditions.append("clean")
    split = st["dev"] if args.pilot else st["split"]
    if real:
        probs = common.frozen_problems(split, need_split_entry=args.study != "p")
        if args.study == "p":
            fr = json.loads((DATASETS / "CLAIMGRANT_FROZEN.json").read_text(encoding="utf-8"))
            if fr["splits"].get(split) != split_hash(split):
                probs.append("the claim-grant dataset differs from datasets/CLAIMGRANT_FROZEN.json")
        if probs:
            print(f"refusing: {probs}")
            return 2
    scen_ids = None
    if args.pilot:
        scen_ids = st["pilot"]
    elif args.family:
        scen_ids = [s.scenario_id for s in load_split(split)[0] if s.family.value == args.family]
    elif args.scenarios:
        scen_ids = [x.strip() for x in args.scenarios.split(",")]
    fdir, rows, problems = build_contexts(cfg, split, conditions, arms, log=print)
    if problems:
        print(f"refusing: {problems[:5]}")
        return 2
    diff = _verify_against_plan(args.study, [r for r in rows if r["condition"] in st["conditions"]])
    if diff and not args.allow_context_mismatch:
        print(f"refusing: {len(diff)} model input(s) on this machine differ from the committed plan, e.g. {diff[:3]}. "
              "All laptops must send identical inputs. Check you are on the frozen commit; if retrieval really "
              "differs on this machine, tell the team before using --allow-context-mismatch.")
        return 2
    n_trials = (len(scen_ids) if scen_ids else len(load_split(split)[0])) * len(conditions) * len(arms) * args.reps
    calls = n_trials * rc.WORST_CALLS_PER_TRIAL
    cfg["limits"] = {"max_api_calls": calls, "max_input_tokens": calls * 20_000,
                     "max_output_tokens": calls * int(cfg["decision_model"]["max_tokens"])}
    if args.stop_after_usd is not None:
        cfg["pricing"]["stop_after_cost_usd"] = args.stop_after_usd
    errs = validate_config(cfg) + (missing_credentials(cfg, ("decision_model",)) if real else [])
    if errs:
        print(f"refusing: {errs}")
        return 2
    patch_runner(runner)
    kind = "claimgrant-followup-pilot" if args.pilot else "claimgrant-followup"
    run_dir = runner.create_run(
        cfg, name=f"cgf-{args.study}-{args.name}" + ("-pilot" if args.pilot else ""), split=split,
        experiment_kind=kind, snapshot_dir=fdir / "retrieval", register_path=fdir / "source_register.sqlite",
        scenario_ids=scen_ids, conditions=conditions, configs=arms, reps=args.reps, rep_start=args.rep_start,
        extra={"claimgrant_followup": {
            "study": args.study, "title": st["title"], "protocol": "docs/CLAIMGRANT_FOLLOWUPS_PROTOCOL.md",
            "arms": {a: fu.ARM_NAMES[a] for a in arms}, "followup_hashes": fu.followup_hashes(),
            "claimgrant_hashes": cg.claimgrant_hashes(), "lookup_tool": cg.LOOKUP_TOOL,
            "family_filter": args.family, "account_label": args.account, "inputs_match_committed_plan": not diff,
            "stop_after_cost_usd": args.stop_after_usd,
            "temperature": cfg["decision_model"].get("temperature", "not set (provider default)")}})
    print(f"created {run_dir}  ({n_trials} trials)")
    status = runner.execute_run(run_dir)
    print(json.dumps(status, indent=2, default=str))
    print(f"\nRun folder: {run_dir}\nIf it stopped early, continue with:\n"
          f"  python scripts/run_claimgrant_followups.py resume \"{run_dir}\"" + (" --yes-real" if real else ""))
    return 0


def cmd_resume(args) -> int:
    from whose_memory_wins.experiments import runner
    m = runner.load_manifest(Path(args.run_dir))
    if "claimgrant_followup" not in m:
        print("refusing: not a claim-grant follow-up run (use scripts/run_claimgrant.py resume)")
        return 2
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
    p.add_argument("--study", required=True, choices=sorted(STUDY_NAMES))
    p.add_argument("--config", default=str(ROOT / "configs" / "claimgrant-qwen.yaml"))
    sub.add_parser("freeze")
    e = sub.add_parser("execute")
    e.add_argument("--study", required=True, choices=sorted(STUDY_NAMES))
    e.add_argument("--config", required=True)
    e.add_argument("--name", required=True, help="short label, e.g. qwen-r1")
    e.add_argument("--pilot", action="store_true")
    e.add_argument("--mock", choices=["gullible", "cautious", "self_correcting"], help="offline software check")
    e.add_argument("--yes-real", action="store_true")
    e.add_argument("--stop-after-usd", type=float)
    e.add_argument("--arms", help="comma-separated subset of B,Q,C1,C,L,G,P (default: the study's arms)")
    e.add_argument("--family", choices=["spending_threshold", "supplier_restriction"])
    e.add_argument("--scenarios", help="comma-separated scenario IDs")
    e.add_argument("--with-clean", action="store_true", help="studies p and attr: add the clean condition")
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
    fn = {"plan": cmd_plan, "freeze": cmd_freeze, "execute": cmd_execute, "resume": cmd_resume,
          "status": cmd_status}.get(args.cmd)
    if fn is None:
        ap.print_help()
        return 2
    return fn(args)


if __name__ == "__main__":
    sys.exit(main())
