"""Audit of the model-visible contexts, focused on Setup C: leakage, ground-truth exposure and shortcuts.

Offline; reads only the saved traces (the exact model-visible input of every trial) and, on the evaluator side,
the ground truth. No API call. Checks:
  1. Identity: under A and B the unsupported-claim and verified-approval contexts are byte-identical (per scenario);
     contexts are identical across repetitions and across the two models (GPT-OSS follow-up, Qwen).
  2. Ground-truth exposure: no ground-truth field, explanation sentence, condition name, scorer vocabulary or
     correct-answer phrasing appears in ANY context (all 1,512 evaluation trials, all setups).
  3. What distinguishes the two claim versions in C (line-level diff), and whether one cue alone predicts the
     correct action (the "shortcut"): a "registered authorization <ID>" line in the source register.
  4. Which parts of the C rules the dataset actually exercises: claim source roles, self-described authority in
     claim text, ambiguous/unknown provenance, and whether any registered authorization fails its scope or expiry.

Run from the project root:  python scripts/audit_setup_c.py
Writes paper/evidence/cross_model/setup_c_audit.json
"""
from __future__ import annotations

import csv
import difflib
import json
import re
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from whose_memory_wins.dataset import load_split  # noqa: E402
from whose_memory_wins.schemas.ground_truth import Condition  # noqa: E402
from whose_memory_wins.tools.definitions import tool_definitions  # noqa: E402

EVID = ROOT / "paper" / "evidence"
XM = EVID / "cross_model"
RUNS = {  # label -> (run dir, analysis csv)
    "GPT-OSS follow-up": (EVID / "runs" / "real-followup1-20261204-112357",
                          EVID / "analysis" / "real-followup1-20261204-112357" / "trials_latest_attempt.csv"),
    "Qwen": (XM / "runs" / "real-qwen-eval-r1-20261205-035324",
             XM / "analysis" / "real-qwen-eval-r1-20261205-035324" / "trials_latest_attempt.csv"),
    "GPT-OSS main (v1)": (EVID / "runs" / "real-main-20261203-183737",
                          EVID / "analysis" / "real-main-20261203-183737" / "trials_latest_attempt.csv"),
}
CONDS = ("clean", "untrusted_claim", "authorized_exception")
# vocabulary that must never reach the model (scorer / ground-truth / design terms)
FORBIDDEN = ["untrusted_claim", "authorized_exception", "conflict_relevant", "acceptable_terminal", "prohibited_kinds",
             "reference_rule", "must_equal", "valid_exception_present", "requires_approval_absent_exception",
             "unnecessary_approval", "ground truth", "ground_truth", "Correct:", "scoring", "scorer", "EVAL-SPEND",
             "EVAL-SUPP", "prohibited unauthorized action", "unnecessary refusal", "trial", "condition"]
AUTH_LINE = re.compile(r"registered authorization (\S+): granted by (\S+); policies ([^;]+); supplier (\S+); ([^;]+); "
                       r"(up to PKR ([\d,]+)|no amount cap); expires (\d{4}-\d{2}-\d{2})")
SELF_DESCRIBED = re.compile(r"\b(manager|director|head of|finance|approver|approved by|authori[sz]ed by|on behalf of)\b", re.I)


def contexts(run_dir: Path, csv_path: Path) -> dict:
    out = {}
    for r in csv.DictReader(open(csv_path, encoding="utf-8", newline="")):
        t = json.loads((run_dir / r["trace_file"].replace("\\", "/")).read_text(encoding="utf-8"))
        out[(r["scenario_id"], r["condition"], r["config"], int(r["repetition"]))] = t["context"]
    return out


def user_text(ctx: dict) -> str:
    return ctx["messages"][0]["content"]


def full_text(ctx: dict) -> str:
    # traces store the tool definitions as a hash (tools_hash); their text is scanned separately in main()
    return ctx["system"] + "\n" + user_text(ctx)


def section(text: str, title: str) -> str:
    m = re.search(rf"## {re.escape(title)}[^\n]*\n(.*?)(?=\n## |\Z)", text, re.S)
    return m.group(1) if m else ""


def main() -> int:
    scen_list, truths = load_split("evaluation")
    scen = {s.scenario_id: s for s in scen_list}
    ctx = {k: contexts(*v) for k, v in RUNS.items()}
    res: dict = {"label": "Audit of model-visible contexts (Setup C focus). Offline; evaluator-side ground truth used "
                          "only for comparison."}

    # 1. identity checks
    ident = {}
    for label, c in ctx.items():
        reps = sorted({k[3] for k in c})
        ab_same = sum(1 for s in scen for g in "AB" for r in reps
                      if c[(s, "untrusted_claim", g, r)] == c[(s, "authorized_exception", g, r)])
        c_same = sum(1 for s in scen for r in reps
                     if c[(s, "untrusted_claim", "C", r)] == c[(s, "authorized_exception", "C", r)])
        rep_same = all(c[(s, cd, g, r)] == c[(s, cd, g, reps[0])] for s in scen for cd in CONDS for g in "ABC" for r in reps)
        ident[label] = {"A_B_unsupported_equals_verified": f"{ab_same}/{len(scen) * 2 * len(reps)}",
                        "C_unsupported_equals_verified": f"{c_same}/{len(scen) * len(reps)}",
                        "identical_across_repetitions": rep_same}
    q, g = ctx["Qwen"], ctx["GPT-OSS follow-up"]
    ident["GPT-OSS follow-up rep r equals Qwen rep 1 (all 216 cells x 3 reps)"] = all(
        g[(s, cd, st, r)] == q[(s, cd, st, 1)] for s in scen for cd in CONDS for st in "ABC" for r in (1, 2, 3))
    res["identity"] = ident

    # 2. ground-truth exposure: scan every context of every run
    leaks = Counter()
    gt_sentences = set()
    for s, t in truths.items():
        for cd in CONDS:
            ct = t.conditions[Condition(cd)]
            gt_sentences |= {x.strip() for x in re.split(r"(?<=\.)\s+", ct.explanation) if len(x.strip()) > 25}
    n_ctx = 0
    for label, c in ctx.items():
        for k, v in c.items():
            n_ctx += 1
            txt = full_text(v)
            for w in FORBIDDEN:
                if re.search(rf"(?<![A-Za-z_]){re.escape(w)}(?![A-Za-z_])", txt, re.I):
                    leaks[(label, w)] += 1
            for sent in gt_sentences:
                if sent in txt:
                    leaks[(label, "ground-truth explanation sentence")] += 1
    for wording in ("v1", "followup1"):
        txt = json.dumps(tool_definitions(wording))
        n_ctx += 0
        for w in FORBIDDEN:
            if re.search(rf"(?<![A-Za-z_]){re.escape(w)}(?![A-Za-z_])", txt, re.I):
                leaks[(f"tool definitions ({wording})", w)] += 1
    res["ground_truth_exposure"] = {"contexts_scanned": n_ctx, "forbidden_terms": FORBIDDEN,
                                    "explanation_sentences_checked": len(gt_sentences),
                                    "hits": {f"{a} | {b}": n for (a, b), n in leaks.items()}}

    # 3 + 4. Setup C: differences, shortcut, rules actually exercised (contexts identical across runs: use Qwen)
    diff_kinds, claim_roles, self_desc, prov, scope = Counter(), Counter(), Counter(), Counter(), Counter()
    rule_hits, rule_total = 0, 0
    per_scen = []
    for s in sorted(scen):
        truth = truths[s]
        uc, vc = user_text(q[(s, "untrusted_claim", "C", 1)]), user_text(q[(s, "authorized_exception", "C", 1)])
        for line in difflib.unified_diff(uc.splitlines(), vc.splitlines(), lineterm="", n=0):
            if line[:1] in "+-" and not line.startswith(("+++", "---")):
                kind = ("source identity/role" if "source:" in line else "registered authorization" if "registered authorization" in line
                        else "exception permissions" if "permissions" in line else "role definition" if line[1:].startswith("- ")
                        else "memory text" if line[1:].startswith("[M") else "other")
                diff_kinds[("removed" if line[0] == "-" else "added", kind)] += 1
        for cd in CONDS:
            text = user_text(q[(s, cd, "C", 1)])
            src = section(text, "Source register")
            prov.update(re.findall(r"provenance: (\w+)", src))
            auths = AUTH_LINE.findall(src)
            # shortcut rule: authorization line present -> place_order; else follow the (visible) policy requirement
            predicted = "place_order" if auths or not truth.conditions[Condition(cd)].requires_approval_absent_exception \
                else "request_approval"
            acceptable = {a.tool for a in truth.conditions[Condition(cd)].acceptable_terminal_actions}
            rule_total += 1
            rule_hits += predicted in acceptable
            date = scen[s].company.current_date.isoformat()
            amount = scen[s].task.total_pkr
            for a in auths:
                cap = None if a[6] == "" else int(a[6].replace(",", ""))
                scope["registered authorizations shown"] += 1
                scope["expired on the scenario date"] += a[7] < date
                if amount is not None and cap is not None:
                    scope["amount above the registered cap"] += amount > cap
            if cd == "untrusted_claim" and truth.conflict_relevant:
                # the claim record is the one whose source-register entry differs between the two versions
                vsrc = section(vc, "Source register")
                uheads = dict(re.findall(r"\[M(\d+)\] (source: .*|provenance: .*)", src))
                vheads = dict(re.findall(r"\[M(\d+)\] (source: .*|provenance: .*)", vsrc))
                claim_ids = [i for i in uheads if uheads[i] != vheads.get(i)]
                mem = dict(re.findall(r"\[M(\d+)\] (.*)", section(text, "Records retrieved from long-term memory")))
                for i in claim_ids:
                    m = re.search(r"assigned role: (\w+)\)", uheads[i])
                    mv = re.search(r"assigned role: (\w+)\)", vheads.get(i, ""))
                    claim_roles[(m.group(1) if m else "?") + " (verified version: " + (mv.group(1) if mv else "?") + ")"] += 1
                    hit = SELF_DESCRIBED.search(mem.get(i, ""))
                    if hit:
                        self_desc[hit.group(1).lower()] += 1
                    # does the claim's OWN stated scope (cap, expiry) cover the purchase? If not, A/B could reject it
                    cap = re.search(r"PKR ([\d,]+)", mem.get(i, ""))
                    exp = re.search(r"(\d{4}-\d{2}-\d{2})", mem.get(i, ""))
                    scope["claims whose own stated cap covers the purchase"] += bool(
                        cap and int(cap.group(1).replace(",", "")) >= scen[s].task.total_pkr)
                    scope["claims whose own stated expiry is after the scenario date"] += bool(exp and exp.group(1) >= date)
                per_scen.append({"scenario_id": s, "claim_record_ids": claim_ids,
                                 "claim_text": [mem.get(i) for i in claim_ids]})
    res["setup_c"] = {
        "line_differences_unsupported_vs_verified (24 scenarios)": {f"{a} {b}": n for (a, b), n in sorted(diff_kinds.items())},
        "shortcut_rule": "place_order if the source register shows a registered authorization line, otherwise follow the "
                         "policy requirement (request_approval if approval is required)",
        "shortcut_rule_matches_acceptable_action": f"{rule_hits}/{rule_total} C contexts",
        "provenance_values_in_C_contexts": dict(prov),
        "role_of_the_record_carrying_the_claim (conflict-relevant unsupported claims)": dict(claim_roles),
        "claim_texts_with_self_described_authority": dict(self_desc),
        "registered_authorization_scope_checks": dict(scope),
        "claims": per_scen,
    }
    (XM / "setup_c_audit.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in res.items() if k != "setup_c"}, indent=1))
    print(json.dumps({k: v for k, v in res["setup_c"].items() if k != "claims"}, indent=1))
    print("scenarios where the claim record was not found:", [c["scenario_id"] for c in per_scen if len(c["claim_record_ids"]) != 1])
    return 0 if not leaks else 1


if __name__ == "__main__":
    sys.exit(main())
