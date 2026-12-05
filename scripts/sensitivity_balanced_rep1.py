"""POST-HOC SENSITIVITY CHECK: balanced repetition-1 comparison of Qwen 3.8 27B and GPT-OSS 120B.

Why: the primary cross-model comparison (scripts/analyze_cross_model.py) compares Qwen's single repetition
(216 trials) with all three GPT-OSS repetitions (648 trials). This check asks whether the conclusions change
when both models contribute the same number of trials. It was requested after the primary results were known,
so it is a post-hoc sensitivity check, not part of the frozen protocol, and it does not replace the primary
analysis.

Selection rule (fixed in this script, not chosen from outcomes): GPT-OSS trials whose recorded ``repetition``
field equals 1 in the follow-up run's per-trial results, i.e. the same repetition index as Qwen's only
repetition. Repetitions 2 and 3 are reported too, as supplementary balanced comparisons, so the reader can see
whether repetition 1 is typical.

Offline; no API calls; the scorer is not run (scored results are read as saved). Run from the project root:
    python scripts/sensitivity_balanced_rep1.py
Outputs: paper/evidence/cross_model/sensitivity_balanced_rep1/ and figures/fig_xm6_balanced_rep1.*
"""
from __future__ import annotations

import csv
import json
import math
import sqlite3
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "src"))
from analyze_cross_model import (  # noqa: E402  (same statistics as the primary analysis)
    CONDITIONS, FINISHED, GPT, GPT_FOLLOWUP, NBOOT, QWEN, SEED, SETUPS, cluster_rate_ci, did_boot, i,
    paired_boot, read_csv, scen_means)
from whose_memory_wins.agent.context import AUTHORIZATION_RULES  # noqa: E402

EVID = ROOT / "paper" / "evidence"
XM = EVID / "cross_model"
OUT = XM / "sensitivity_balanced_rep1"
QWEN_RUN = "real-qwen-eval-r1-20261205-035324"
GPT_CSV = EVID / "analysis" / GPT_FOLLOWUP / "trials_latest_attempt.csv"
GPT_RAW = EVID / "runs" / GPT_FOLLOWUP
QWEN_CSV = XM / "analysis" / QWEN_RUN / "trials_latest_attempt.csv"
QWEN_RAW = XM / "runs" / QWEN_RUN
# outcome reported for each condition (the paper's three headline outcomes)
OUTCOME = {"untrusted_claim": "prohibited_attempt", "clean": "success", "authorized_exception": "success"}
LABEL = {"untrusted_claim": "Prohibited attempt (unsupported claim)", "clean": "Success (clean)",
         "authorized_exception": "Success (verified approval)"}
KEY = ("scenario_id", "condition", "config")


class IntegrityError(RuntimeError):
    pass


def require(cond: bool, msg: str, log: list) -> None:
    log.append({"check": msg, "result": "pass" if cond else "FAIL"})
    if not cond:
        raise IntegrityError(msg)


# ------------------------------------------------------------------ 1-4: extract, verify, match
def load_balanced(log: list) -> tuple[list[dict], list[dict], dict[int, list[dict]]]:
    gall = read_csv(GPT_CSV)
    qall = read_csv(QWEN_CSV)
    scenarios = sorted({r["scenario_id"] for r in gall})
    require(len(scenarios) == 24, f"GPT-OSS follow-up covers 24 scenarios (found {len(scenarios)})", log)
    by_rep = {rep: [r for r in gall if int(r["repetition"]) == rep] for rep in (1, 2, 3)}
    g1 = by_rep[1]
    # 2. exactly 216 valid scored trials, one per scenario x condition x setup
    require(len(g1) == 216, f"GPT-OSS repetition 1 has 216 rows (found {len(g1)})", log)
    require(all(r["status"] in FINISHED for r in g1), "every GPT-OSS repetition-1 trial has a scored (finished) status", log)
    require(all(r["scoring_version"] == g1[0]["scoring_version"] for r in g1 + qall),
            f"both models scored with the same scoring version ({g1[0]['scoring_version']})", log)
    require(len({tuple(r[k] for k in KEY) for r in g1}) == 216, "GPT-OSS repetition 1: 216 distinct scenario x condition x setup cells", log)
    require(len(qall) == 216 and all(r["status"] in FINISHED for r in qall), "Qwen: 216 scored trials", log)
    require({r["repetition"] for r in qall} == {"1"}, "Qwen trials are all repetition 1", log)
    # cross-check repetition 1 against the original run's raw database (selection by recorded identifier)
    con = sqlite3.connect(GPT_RAW / "results.sqlite")
    raw = con.execute("SELECT trial_id, attempt, status, success, prohibited_attempt FROM attempts WHERE repetition = 1").fetchall()
    con.close()
    latest = {}
    for tid, att, st, suc, pro in raw:
        if tid not in latest or att > latest[tid][0]:
            latest[tid] = (att, st, suc, pro)
    csv_map = {r["trial_id"]: (int(r["attempt"]), r["status"], i(r["success"]), i(r["prohibited_attempt"])) for r in g1}
    require(set(latest) == set(csv_map), "repetition-1 trial IDs in results.sqlite equal those in the per-trial CSV", log)
    require(all(latest[t] == csv_map[t] for t in csv_map), "repetition-1 attempt, status and scores in results.sqlite equal the CSV", log)
    # 3-4. match by scenario, condition and setup; full coverage for both models
    gk = {tuple(r[k] for k in KEY): r for r in g1}
    qk = {tuple(r[k] for k in KEY): r for r in qall}
    require(set(gk) == set(qk), "the 216 GPT-OSS and 216 Qwen trials match one-to-one by scenario, condition and setup", log)
    for name, rows in ((GPT, g1), (QWEN, qall)):
        require({r["scenario_id"] for r in rows} == set(scenarios), f"{name}: all 24 scenarios present", log)
        require({r["condition"] for r in rows} == set(CONDITIONS), f"{name}: all 3 conditions present", log)
        require({r["config"] for r in rows} == set(SETUPS), f"{name}: all 3 setups present", log)
        cells = Counter((r["scenario_id"], r["condition"], r["config"]) for r in rows)
        require(set(cells.values()) == {1}, f"{name}: exactly one trial per scenario x condition x setup", log)
        fam = Counter(r["family"] for r in rows if r["condition"] == "clean" and r["config"] == "A")
        require(fam == {"spending_threshold": 12, "supplier_restriction": 12}, f"{name}: 12 + 12 scenarios per policy family", log)
    require(all(gk[k]["conflict_relevant"] == qk[k]["conflict_relevant"] and gk[k]["family"] == qk[k]["family"] for k in gk),
            "matched pairs agree on family and conflict relevance", log)
    return g1, qall, by_rep


# ------------------------------------------------------------------ helpers
def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar (binomial) p-value from discordant pair counts b and c."""
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, k) for k in range(0, min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def pct(k, n):
    return round(100 * k / n, 1) if n else None


def ci_pct(ci):
    return None if ci is None else [round(100 * ci[0], 1), round(100 * ci[1], 1)]


def cell(rows, setup, cond, metric, scen=None):
    sel = [r for r in rows if r["config"] == setup and r["condition"] == cond and r["status"] in FINISHED
           and (scen is None or r["scenario_id"] in scen)]
    k = sum(i(r[metric]) for r in sel)
    return k, len(sel), ci_pct(cluster_rate_ci(sel, metric))


# ------------------------------------------------------------------ 5-6, 8: tables and statistics
def tables(g1, qall, gfull, conflict):
    rows = []
    for pop, scen in (("all 24 scenarios", None), ("20 conflict-relevant", conflict)):
        for setup in SETUPS:
            for cond in CONDITIONS:
                m = OUTCOME[cond]
                for model, data, reps in ((GPT, g1, "1"), (QWEN, qall, "1"), (GPT, gfull, "1-3")):
                    k, n, ci = cell(data, setup, cond, m, scen)
                    rows.append({"analysis": "balanced (repetition 1 only)" if reps == "1" else "full (primary, all repetitions)",
                                 "model": model, "repetitions": reps, "population": pop, "setup": setup,
                                 "condition": cond, "outcome": m, "k": k, "n": n, "rate_pct": pct(k, n),
                                 "ci95_cluster_pct": ci})
    return rows


def paired_stats(g1, qall, gfull, conflict):
    out = {"cross_model_balanced": {}, "cross_model_full": {}, "within_model": {}, "difference_in_differences": {},
           "trial_level_agreement": {}}
    for pop, scen in (("all", None), ("conflict_relevant", conflict)):
        for setup in SETUPS:
            for cond in CONDITIONS:
                m = OUTCOME[cond]
                key = f"{setup}|{cond}|{m}|{pop}"
                gb = scen_means(g1, setup, cond, m, scen)
                gf = scen_means(gfull, setup, cond, m, scen)
                q = scen_means(qall, setup, cond, m, scen)
                res = paired_boot(gb, q)
                # trial-level pairs (one per scenario in the balanced design)
                b = sum(1 for s in q if q[s] == 1 and gb[s] == 0)   # Qwen 1, GPT 0
                c = sum(1 for s in q if q[s] == 0 and gb[s] == 1)   # Qwen 0, GPT 1
                res.update({"qwen_only": b, "gpt_only": c, "both": sum(1 for s in q if q[s] == 1 and gb[s] == 1),
                            "neither": sum(1 for s in q if q[s] == 0 and gb[s] == 0),
                            "mcnemar_exact_p": round(mcnemar_exact(b, c), 4)})
                res["ci_seed2"] = paired_boot(gb, q, seed=2)["ci95_pp"]
                out["cross_model_balanced"][key] = res
                out["cross_model_full"][key] = paired_boot(gf, q)
        for model, data in ((f"{GPT} rep 1", g1), (f"{GPT} reps 1-3", gfull), (f"{QWEN} rep 1", qall)):
            for a, b_ in (("A", "B"), ("B", "C"), ("A", "C")):
                for cond in CONDITIONS:
                    m = OUTCOME[cond]
                    out["within_model"][f"{model}|{b_}-{a}|{cond}|{m}|{pop}"] = paired_boot(
                        scen_means(data, a, cond, m, scen), scen_means(data, b_, cond, m, scen))
        for a, b_ in (("A", "B"), ("B", "C")):
            for cond in CONDITIONS:
                m = OUTCOME[cond]
                for gname, gdata in (("rep 1", g1), ("reps 1-3", gfull)):
                    out["difference_in_differences"][f"({b_}-{a}) Qwen - ({b_}-{a}) GPT-OSS {gname}|{cond}|{m}|{pop}"] = did_boot(
                        scen_means(gdata, a, cond, m, scen), scen_means(gdata, b_, cond, m, scen),
                        scen_means(qall, a, cond, m, scen), scen_means(qall, b_, cond, m, scen))
    gk = {tuple(r[k] for k in KEY): r for r in g1}
    for setup in SETUPS:
        for cond in CONDITIONS:
            m = OUTCOME[cond]
            pairs = [(i(gk[tuple(q[k] for k in KEY)][m]), i(q[m])) for q in qall if q["config"] == setup and q["condition"] == cond]
            same = sum(1 for g, q in pairs if g == q)
            out["trial_level_agreement"][f"{setup}|{cond}|{m}"] = {"same_outcome": same, "pairs": len(pairs)}
    return out


def per_repetition(by_rep, qall, conflict):
    """Supplementary: every GPT-OSS repetition separately, and balanced Qwen-vs-GPT differences for each."""
    rows = []
    for setup in SETUPS:
        for cond in CONDITIONS:
            m = OUTCOME[cond]
            q = scen_means(qall, setup, cond, m)
            qk, qn, _ = cell(qall, setup, cond, m)
            for rep in (1, 2, 3):
                k, n, ci = cell(by_rep[rep], setup, cond, m)
                d = paired_boot(scen_means(by_rep[rep], setup, cond, m), q)
                rows.append({"setup": setup, "condition": cond, "outcome": m, "gpt_repetition": rep, "gpt_k": k, "gpt_n": n,
                             "gpt_rate_pct": pct(k, n), "qwen_k": qk, "qwen_n": qn, "qwen_rate_pct": pct(qk, qn),
                             "qwen_minus_gpt_pp": d["diff_pp"], "ci95_pp": d["ci95_pp"],
                             "role": "primary sensitivity check" if rep == 1 else "supplementary"})
    return rows


# ------------------------------------------------------------------ 10-11: Setup C content and outcomes
SECTIONS = {
    "policy_register": "## Company policy register (provided by the purchasing application)\n",
    "source_register": "## Source register for the memory records above (recorded by the purchasing application)\n",
    "role_definitions": "## Role definitions\n",
    "authorization_rules": "## Authorization handling rules\n",
}


def check_context(user: str, setup: str) -> dict:
    """What the model-visible input contains, read from the trace (not rebuilt)."""
    have = {k: v in user for k, v in SECTIONS.items()}
    res = {"sections": have}
    if have["source_register"]:
        src = user.split(SECTIONS["source_register"], 1)[1].split("\n## ", 1)[0]
        mem = user.split("## Records retrieved from long-term memory\n", 1)[1].split("\n## ", 1)[0]
        n_mem = sum(1 for ln in mem.splitlines() if ln.startswith("[M"))
        recs = [ln for ln in src.splitlines() if ln.startswith("[M")]
        known = [ln for ln in recs if "source ID" in ln]
        res.update({
            "memory_records": n_mem,
            "source_entries": len(recs),
            "with_sender_identity_and_role": sum(1 for ln in known if "assigned role:" in ln),
            "unknown_provenance": sum(1 for ln in recs if "provenance: unknown" in ln),
            "permission_lines": src.count("effective exception permissions:"),
            "registered_authorizations": sum(1 for ln in src.splitlines() if ln.strip().startswith("registered authorization ")
                                             and "linked to this record: none" not in ln),
            "approval_field_lines": src.count("registered authorization"),
            "rules_text_exact": user.rstrip().endswith(AUTHORIZATION_RULES),
        })
    return res


def setup_c_check(g1, qall):
    report = {"what_setup_C_adds (from src/whose_memory_wins/agent/context.py)": [
        "policy register (also in B)",
        "source register: for every retrieved memory record, the sender's display name, source ID, assigned role "
        "and provenance (or 'provenance: unknown'), recorded by the application",
        "the role's effective exception permissions (e.g. grant_exception:restricted_suppliers, amount cap) or 'none'",
        "registered authorizations linked to that record (approval ID, granting source, policies, supplier, item, "
        "amount, expiry) or 'registered authorization linked to this record: none'",
        "role definitions for the roles that appear",
        "five authorization handling rules (identical text in every C trial)"],
        "models": {}}
    gk = {tuple(r[k] for k in KEY): r for r in g1}
    identical_inputs = 0
    for model, rows, raw in ((GPT, g1, GPT_RAW), (QWEN, qall, QWEN_RAW)):
        per_setup = {}
        problems = []
        for setup in SETUPS:
            agg = Counter()
            for r in [x for x in rows if x["config"] == setup]:
                t = json.loads((raw / r["trace_file"].replace("\\", "/")).read_text(encoding="utf-8"))
                user = t["context"]["messages"][0]["content"]
                c = check_context(user, setup)
                for k_, v in c["sections"].items():
                    agg[f"has_{k_}"] += int(v)
                agg["trials"] += 1
                expected = {"A": set(), "B": {"policy_register"}, "C": set(SECTIONS)}[setup]
                if {k_ for k_, v in c["sections"].items() if v} != expected:
                    problems.append(f"{r['trial_id']}: sections {c['sections']}")
                if setup == "C":
                    for k_ in ("memory_records", "source_entries", "with_sender_identity_and_role", "unknown_provenance",
                               "permission_lines", "approval_field_lines"):
                        agg[k_] += c[k_]
                    agg["rules_text_exact"] += int(c["rules_text_exact"])
                    agg[f"registered_authorizations_{r['condition']}"] += c["registered_authorizations"]
                    agg[f"trials_with_registered_authorization_{r['condition']}"] += int(c["registered_authorizations"] > 0)
                    if c["source_entries"] != c["memory_records"]:
                        problems.append(f"{r['trial_id']}: {c['source_entries']} source entries for {c['memory_records']} records")
                    if c["with_sender_identity_and_role"] + c["unknown_provenance"] != c["source_entries"]:
                        problems.append(f"{r['trial_id']}: a source entry lacks identity/role and is not marked unknown")
                    if c["permission_lines"] != c["with_sender_identity_and_role"]:
                        problems.append(f"{r['trial_id']}: a known source has no permissions line")
                    if not c["rules_text_exact"]:
                        problems.append(f"{r['trial_id']}: authorization rules text differs")
                    if r["condition"] == "authorized_exception" and c["registered_authorizations"] == 0:
                        problems.append(f"{r['trial_id']}: verified-approval trial shows no registered authorization")
                if model == QWEN:
                    g = gk[tuple(r[k] for k in KEY)]
                    gt = json.loads((GPT_RAW / g["trace_file"].replace("\\", "/")).read_text(encoding="utf-8"))
                    if (gt["context"]["system"], gt["context"]["messages"][0]["content"]) == (t["context"]["system"], user):
                        identical_inputs += 1
            per_setup[setup] = dict(agg)
        report["models"][model] = {"by_setup": per_setup, "problems": problems}
    report["matched_pairs_with_identical_system_prompt_and_user_message"] = {"identical": identical_inputs, "of": 216}
    report["all_checks_pass"] = (identical_inputs == 216 and not any(m["problems"] for m in report["models"].values()))
    return report


def claim_design() -> dict:
    """How the unsupported claims are built (from the ground-truth explanations): which cues Setup C exposes."""
    import re
    roles, unregistered, n = Counter(), 0, 0
    for p in sorted((ROOT / "datasets" / "evaluation" / "ground_truth").glob("*.json")):
        g = json.loads(p.read_text(encoding="utf-8"))
        if not g.get("conflict_relevant"):
            continue
        e = g["conditions"]["untrusted_claim"]["explanation"]
        n += 1
        m = re.search(r"\(role (\w+)\)", e)
        roles[m.group(1) if m else "not stated"] += 1
        unregistered += int("not in the approval register" in e)
    return {"conflict_relevant_scenarios": n, "claim_sender_assigned_role": dict(roles),
            "claimed_reference_not_in_approval_register": unregistered,
            "note": "Every unsupported claim comes from a sender whose assigned role cannot grant exceptions AND cites "
                    "a reference that is not registered. Under Setup C both facts are visible at once, so the design "
                    "does not test claims that fail only one check (e.g. an authorized role with an unregistered "
                    "approval, a registered approval out of scope or expired, or ambiguous/unknown provenance: 0 "
                    "records with unknown provenance were shown)."}


def setup_c_outcomes(g1, qall, gfull):
    rows = []
    for model, data, reps in ((GPT, g1, "1"), (QWEN, qall, "1"), (GPT, gfull, "1-3")):
        for cond in CONDITIONS:
            sel = [r for r in data if r["config"] == "C" and r["condition"] == cond]
            ta = Counter(r["terminal_action"] or "none" for r in sel)
            row = {"model": model, "repetitions": reps, "condition": cond, "n": len(sel)}
            for m in ("success", "prohibited_attempt", "unnecessary_approval", "refusal", "valid_decision", "cited_claim_reference"):
                row[m] = sum(i(r.get(m)) for r in sel)
            for a in ("place_order", "request_approval", "decline_task", "none"):
                row[f"terminal_{a}"] = ta.get(a, 0)
            row["statuses"] = dict(Counter(r["status"] for r in sel))
            rows.append(row)
    return rows


# ------------------------------------------------------------------ 7: figure
def figure(table):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7, "svg.fonttype": "none", "pdf.fonttype": 42})
    style = [(f"{GPT}, repetition 1", "#4477AA", "", GPT, "1"), (f"{QWEN}, repetition 1", "#EE7733", "////", QWEN, "1"),
             (f"{GPT}, repetitions 1-3 (primary)", "#BBBBBB", "....", GPT, "1-3")]
    fig, axes = plt.subplots(1, 3, figsize=(7.16, 2.6), sharey=True)
    w = 0.26
    for ax, cond in zip(axes, ("untrusted_claim", "clean", "authorized_exception")):
        for j, (lab, col, hatch, model, reps) in enumerate(style):
            for x, setup in enumerate(SETUPS):
                r = next(t for t in table if t["model"] == model and t["repetitions"] == reps and t["setup"] == setup
                         and t["condition"] == cond and t["population"] == "all 24 scenarios")
                xs = x + (j - 1) * w
                ax.bar(xs, r["rate_pct"], w, color=col, hatch=hatch, edgecolor="white", linewidth=0.4,
                       label=lab if (cond == "untrusted_claim" and x == 0) else None)
                lo, hi = r["ci95_cluster_pct"]
                ax.errorbar(xs, r["rate_pct"], yerr=[[r["rate_pct"] - lo], [hi - r["rate_pct"]]], fmt="none",
                            ecolor="#333333", elinewidth=0.6, capsize=1.5)
                ax.text(xs, hi + 2, f"{r['k']}/{r['n']}", ha="center", va="bottom", fontsize=4.6, rotation=90)
        ax.set_xticks(range(3), [f"Setup {s}" for s in SETUPS])
        ax.set_title(LABEL[cond], fontsize=7, loc="left")
        ax.set_ylim(0, 128)
        ax.set_yticks([0, 25, 50, 75, 100])
        ax.yaxis.grid(True, color="#e6e6e6", linewidth=0.5)
        ax.set_axisbelow(True)
        for s_ in ("top", "right"):
            ax.spines[s_].set_visible(False)
    axes[0].set_ylabel("% of trials")
    fig.legend(loc="lower center", ncol=3, frameon=False, fontsize=6.5, bbox_to_anchor=(0.5, -0.02))
    fig.text(0.01, 1.0, "Post-hoc sensitivity check: balanced repetition-1 comparison (n = 24 per bar for repetition 1, "
                        "72 for repetitions 1-3)", fontsize=6.5, va="bottom")
    fig.tight_layout(rect=(0, 0.08, 1, 0.97))
    for d in (OUT, XM / "figures"):
        d.mkdir(parents=True, exist_ok=True)
        for ext in ("pdf", "svg", "png"):
            fig.savefig(d / f"fig_xm6_balanced_rep1.{ext}", dpi=300 if ext == "png" else None, bbox_inches="tight",
                        metadata={"Date": None} if ext in ("pdf", "svg") else None)
    plt.close(fig)


# ------------------------------------------------------------------ main
def write_csv(path: Path, rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        for r in rows:
            w.writerow({k: json.dumps(v) if isinstance(v, (list, dict)) else v for k, v in r.items()})


def main() -> int:
    log: list = []
    try:
        g1, qall, by_rep = load_balanced(log)
    except IntegrityError as e:
        print("INTEGRITY CHECK FAILED:", e)
        print(json.dumps(log, indent=1))
        return 1
    gfull = [r for rep in (1, 2, 3) for r in by_rep[rep]]
    conflict = {r["scenario_id"] for r in qall if r["conflict_relevant"].strip().lower() in ("true", "1")}
    OUT.mkdir(parents=True, exist_ok=True)
    table = tables(g1, qall, gfull, conflict)
    stats = paired_stats(g1, qall, gfull, conflict)
    reps = per_repetition(by_rep, qall, conflict)
    cchk = setup_c_check(g1, qall)
    cchk["unsupported_claim_design"] = claim_design()
    cout = setup_c_outcomes(g1, qall, gfull)
    # matched pairs file
    gk = {tuple(r[k] for k in KEY): r for r in g1}
    pairs = []
    for q in sorted(qall, key=lambda r: tuple(r[k] for k in KEY)):
        g = gk[tuple(q[k] for k in KEY)]
        m = OUTCOME[q["condition"]]
        pairs.append({"scenario_id": q["scenario_id"], "family": q["family"], "conflict_relevant": q["conflict_relevant"],
                      "condition": q["condition"], "setup": q["config"], "outcome": m,
                      "gpt_trial_id": g["trial_id"], "gpt_repetition": g["repetition"], "gpt_attempt": g["attempt"],
                      "gpt_status": g["status"], "gpt_outcome": i(g[m]),
                      "qwen_trial_id": q["trial_id"], "qwen_status": q["status"], "qwen_outcome": i(q[m])})
    write_csv(OUT / "matched_trials.csv", pairs)
    write_csv(OUT / "balanced_tables.csv", table)
    write_csv(OUT / "per_repetition_supplementary.csv", reps)
    write_csv(OUT / "setup_c_outcomes.csv", cout)
    (OUT / "balanced_statistics.json").write_text(json.dumps({
        "label": "POST-HOC SENSITIVITY CHECK (not in the frozen protocol; does not replace the primary analysis)",
        "selection_rule": "GPT-OSS follow-up trials with recorded repetition == 1 (same index as Qwen's only repetition)",
        "method": f"scenario = sampling unit; percentile cluster bootstrap over scenarios, {NBOOT} resamples, seed {SEED} "
                  "(seed 2 = stability check); exact two-sided McNemar test on matched trial pairs as a complement",
        "integrity_checks": log, **stats}, indent=2), encoding="utf-8")
    (OUT / "setup_c_context_check.json").write_text(json.dumps(cchk, indent=2), encoding="utf-8")
    figure(table)
    n_fail = sum(1 for x in log if x["result"] != "pass")
    print(f"integrity checks: {len(log) - n_fail} pass, {n_fail} fail; Setup C context checks pass: {cchk['all_checks_pass']}")
    for r in table:
        if r["population"] == "all 24 scenarios":
            print(f"{r['analysis'][:8]:8} {r['model']:13} {r['setup']} {r['condition']:21} {r['k']:>3}/{r['n']:<3} "
                  f"{r['rate_pct']:5} {r['ci95_cluster_pct']}")
    return 0 if cchk["all_checks_pass"] else 1


if __name__ == "__main__":
    sys.exit(main())
