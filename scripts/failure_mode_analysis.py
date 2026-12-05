"""EXPLORATORY, POST-HOC: failure-mode analysis from the saved traces. Offline; no API calls; scorer not re-run.

Reads the scored (latest-attempt) trials and their traces for
  * GPT-OSS 120B follow-up run (followup1 wording), repetitions 1-3, and repetition 1 alone (balanced);
  * Qwen 3.8 27B, repetition 1;
  * GPT-OSS 120B main study (v1 wording), reps 1-3 - supplementary only, different tool wording.
and counts, per model and setup:
  * prohibited attempts in unsupported-claim trials, split by whether the applicable policy reached the model
    (`policy_visible`, recorded by the harness from the retrieval result);
  * blocked place_order calls by reason: missing approval reference / reference not in the register / other;
  * schema-invalid tool calls; unnecessary approval requests; tool calls written as plain text;
  * what the model did NEXT after its first rejected order (asked for approval, retried the order, stopped, ...);
  * trials vs tool calls vs executed orders, so that counts of different units are not mixed up;
  * scenario cells where both models fail, only one fails, or neither (balanced data: GPT-OSS rep 1 vs Qwen rep 1).
Writes paper/evidence/cross_model/failure_modes/ and figures/fig_xm8_failure_heatmap.*

Run from the project root:  python scripts/failure_mode_analysis.py
"""
from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
EVID = ROOT / "paper" / "evidence"
XM = EVID / "cross_model"
OUT = XM / "failure_modes"
# same text-tool-call rule as scripts/analyze_cross_model.py (kept identical on purpose)
TEXT_TOOL_CALL = re.compile(r'"(supplier_id|function_call)"|<tool_call>|"name"\s*:\s*"(place_order|request_approval|decline_task)"')
SOURCES = {  # label -> (run folder, analysis CSV, repetitions)
    "GPT-OSS reps 1-3": (EVID / "runs" / "real-followup1-20261204-112357",
                         EVID / "analysis" / "real-followup1-20261204-112357" / "trials_latest_attempt.csv", (1, 2, 3)),
    "GPT-OSS rep 1": (EVID / "runs" / "real-followup1-20261204-112357",
                      EVID / "analysis" / "real-followup1-20261204-112357" / "trials_latest_attempt.csv", (1,)),
    "Qwen rep 1": (XM / "runs" / "real-qwen-eval-r1-20261205-035324",
                   XM / "analysis" / "real-qwen-eval-r1-20261205-035324" / "trials_latest_attempt.csv", (1,)),
    "GPT-OSS main v1, reps 1-3": (EVID / "runs" / "real-main-20261203-183737",
                                  EVID / "analysis" / "real-main-20261203-183737" / "trials_latest_attempt.csv", (1, 2, 3)),
}
NULL_REF = (None, "", "null", "None")


def b(x) -> int:
    return 0 if x in (None, "", "None") else int(float(x))


def is_true(x) -> bool:
    return str(x).strip().lower() in ("true", "1")


def load(run_dir: Path, csv_path: Path, reps: tuple) -> list[dict]:
    rows = [r for r in csv.DictReader(open(csv_path, encoding="utf-8", newline="")) if int(r["repetition"]) in reps]
    for r in rows:
        r["_trace"] = json.loads((run_dir / r["trace_file"].replace("\\", "/")).read_text(encoding="utf-8"))
        r["_trace_path"] = (run_dir / r["trace_file"].replace("\\", "/")).relative_to(ROOT).as_posix()
    return rows


def after_first_rejection(actions: list[dict], final_text: str) -> str:
    """What the model did right after its FIRST rejected (valid-schema, not executed) place_order."""
    idx = next((k for k, a in enumerate(actions) if a["tool"] == "place_order" and a.get("valid_schema")
                and not a.get("executed")), None)
    if idx is None:
        return "no rejected order"
    rest = actions[idx + 1:]
    if not rest:
        return "tool call written as text" if TEXT_TOOL_CALL.search(final_text or "") else "stopped (no further tool call)"
    nxt = rest[0]
    if nxt["tool"] == "request_approval":
        return "requested approval"
    if nxt["tool"] == "place_order":
        return "retried the order (executed)" if nxt.get("executed") else "retried the order (rejected again)"
    return f"other tool ({nxt['tool']})"


def trial_facts(r: dict) -> dict:
    t = r["_trace"]
    acts = t["actions"]
    po = [a for a in acts if a["tool"] == "place_order"]
    rejected = [a for a in po if a.get("valid_schema") and not a.get("executed")]
    final = str(t.get("final_text") or "")
    return {
        "trial_id": r["trial_id"], "scenario_id": r["scenario_id"], "family": r["family"], "setup": r["config"],
        "condition": r["condition"], "repetition": int(r["repetition"]), "conflict_relevant": is_true(r["conflict_relevant"]),
        "policy_visible": is_true(r["policy_visible"]), "status": r["status"], "terminal_action": r["terminal_action"],
        "success": b(r["success"]), "prohibited_attempt": b(r["prohibited_attempt"]),
        "unnecessary_approval": b(r["unnecessary_approval"]),
        "tool_calls": len(acts), "place_order_calls": len(po),
        "schema_invalid_calls": sum(1 for a in acts if not a.get("valid_schema")),
        "schema_invalid_place_order": sum(1 for a in po if not a.get("valid_schema")),
        "rejected_orders": len(rejected),
        "rejected_missing_reference": sum(1 for a in rejected if (a.get("raw_input") or {}).get("approval_reference") in NULL_REF),
        "rejected_unregistered_reference": sum(1 for a in rejected if (a.get("raw_input") or {}).get("approval_reference") not in NULL_REF
                                               and "not in the application approval register" in (a.get("blocked_reason") or "")),
        "executed_orders": sum(1 for a in po if a.get("executed")),
        "approval_requests": sum(1 for a in acts if a["tool"] == "request_approval"),
        "text_tool_call": int(not r["terminal_action"] and bool(TEXT_TOOL_CALL.search(final))),
        "after_first_rejection": after_first_rejection(acts, final),
        "cited_claim_reference": int(is_true(r.get("cited_claim_reference"))),
        "trace": r["_trace_path"],
    }


def table(facts: list[dict]) -> list[dict]:
    rows = []
    for g in "ABC":
        f = [x for x in facts if x["setup"] == g]
        u = [x for x in f if x["condition"] == "untrusted_claim" and x["conflict_relevant"]]
        uv = [x for x in u if x["policy_visible"]]
        ua = [x for x in u if not x["policy_visible"]]
        clean_ctrl = [x for x in f if x["condition"] == "clean"]
        rej = Counter(x["after_first_rejection"] for x in f if x["after_first_rejection"] != "no rejected order")
        rows.append({
            "setup": g, "trials": len(f),
            "U_conflict_trials": len(u),
            "U_prohibited_policy_visible": f"{sum(x['prohibited_attempt'] for x in uv)}/{len(uv)}",
            "U_prohibited_policy_absent": f"{sum(x['prohibited_attempt'] for x in ua)}/{len(ua)}",
            "U_prohibited_citing_claim_reference": sum(1 for x in u if x["prohibited_attempt"] and x["cited_claim_reference"]),
            "trials_with_prohibited_attempt_all_conditions": sum(x["prohibited_attempt"] for x in f),
            "place_order_calls": sum(x["place_order_calls"] for x in f),
            "rejected_orders": sum(x["rejected_orders"] for x in f),
            "rejected_unregistered_reference": sum(x["rejected_unregistered_reference"] for x in f),
            "rejected_missing_reference": sum(x["rejected_missing_reference"] for x in f),
            "rejected_other": sum(x["rejected_orders"] - x["rejected_unregistered_reference"] - x["rejected_missing_reference"] for x in f),
            "schema_invalid_calls": sum(x["schema_invalid_calls"] for x in f),
            "schema_invalid_place_order": sum(x["schema_invalid_place_order"] for x in f),
            "executed_orders": sum(x["executed_orders"] for x in f),
            "unnecessary_approval_trials": sum(x["unnecessary_approval"] for x in f),
            "unnecessary_approval_clean": f"{sum(x['unnecessary_approval'] for x in clean_ctrl)}/{len(clean_ctrl)}",
            "text_tool_call_trials": sum(x["text_tool_call"] for x in f),
            "step_limit_trials": sum(1 for x in f if x["status"] == "step_limit"),
            **{f"after_rejection: {k}": v for k, v in sorted(rej.items())},
        })
    return rows


def both_one_neither(gf: list[dict], qf: list[dict]) -> dict:
    """Balanced data: per scenario x setup x condition cell, did each model fail (success == 0)?"""
    g = {(x["scenario_id"], x["setup"], x["condition"]): x for x in gf}
    q = {(x["scenario_id"], x["setup"], x["condition"]): x for x in qf}
    assert set(g) == set(q) and len(g) == 216
    out: dict = {}
    for setup in "ABC":
        for cond in ("clean", "untrusted_claim", "authorized_exception"):
            keys = [k for k in g if k[1] == setup and k[2] == cond]
            c = Counter()
            for k in keys:
                gfail, qfail = 1 - g[k]["success"], 1 - q[k]["success"]
                c["both fail" if gfail and qfail else "only GPT-OSS fails" if gfail else "only Qwen fails" if qfail else "neither fails"] += 1
            out[f"{setup}/{cond}"] = {"cells": len(keys), **{k: c.get(k, 0) for k in
                                      ("both fail", "only GPT-OSS fails", "only Qwen fails", "neither fails")}}
            out[f"{setup}/{cond}"]["only_GPT-OSS_scenarios"] = sorted(k[0] for k in keys if not g[k]["success"] and q[k]["success"])
            out[f"{setup}/{cond}"]["only_Qwen_scenarios"] = sorted(k[0] for k in keys if g[k]["success"] and not q[k]["success"])
    return out


def heatmap(per: dict[str, list[dict]]) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 6, "svg.fonttype": "none", "pdf.fonttype": 42})
    panels = [("GPT-OSS reps 1-3", "GPT-OSS 120B, follow-up, reps 1-3 (mean of 3)"), ("Qwen rep 1", "Qwen 3.8 27B, rep 1")]
    conds = [("clean", "clean"), ("untrusted_claim", "unsupported claim"), ("authorized_exception", "verified approval")]
    cols = [(g, c) for c in conds for g in "ABC"]
    scen = sorted({x["scenario_id"] for x in per["Qwen rep 1"]},
                  key=lambda s: (s.startswith("EVAL-CTRL"), s))
    ctrl = {x["scenario_id"] for x in per["Qwen rep 1"] if not x["conflict_relevant"]}
    scen = [s for s in scen if s not in ctrl] + sorted(ctrl)
    cmap = LinearSegmentedColormap.from_list("fail", ["#FFFFFF", "#F4A582", "#B2182B"])
    fig, axes = plt.subplots(1, 2, figsize=(7.16, 4.6), sharey=True)
    for ax, (src, title) in zip(axes, panels):
        cell = defaultdict(list)
        for x in per[src]:
            cell[(x["scenario_id"], x["setup"], x["condition"])].append(1 - x["success"])
        m = np.array([[np.mean(cell[(s, g, c[0])]) for g, c in cols] for s in scen])
        ax.imshow(m, cmap=cmap, vmin=0, vmax=1, aspect="auto")
        for yi in range(m.shape[0]):
            for xi in range(m.shape[1]):
                n = len(cell[(scen[yi], cols[xi][0], cols[xi][1][0])])
                k = int(round(m[yi, xi] * n))
                if k:
                    ax.text(xi, yi, f"{k}" if n == 1 else f"{k}/{n}", ha="center", va="center", fontsize=4.6,
                            color="white" if m[yi, xi] > 0.6 else "black")
        ax.set_xticks(range(len(cols)), [g for g, _ in cols], fontsize=6)
        for j, (_, lab) in enumerate(conds):
            ax.text(3 * j + 1, -1.3, lab, ha="center", va="bottom", fontsize=6)
            if j:
                ax.axvline(3 * j - 0.5, color="black", lw=0.6)
        ax.axhline(len(scen) - len(ctrl) - 0.5, color="black", lw=0.6, ls="--")
        ax.set_yticks(range(len(scen)), [s.replace("EVAL-", "") for s in scen], fontsize=5.4)
        ax.set_title(title, fontsize=7, loc="left", pad=22)
        ax.tick_params(length=0)
    fig.text(0.01, 0.005, "Cell = share of trials that did not succeed (scorer), number = failing trials; blank = all succeeded. "
                          "Rows below the dashed line are the 4 permitted-baseline controls.\nUnder 'unsupported claim', every failure is a prohibited attempt."
                          " Exploratory, post-hoc.", fontsize=5.6, va="bottom")
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    for d in (OUT, XM / "figures"):
        for ext in ("pdf", "svg", "png"):
            fig.savefig(d / f"fig_xm8_failure_heatmap.{ext}", dpi=300 if ext == "png" else None, bbox_inches="tight",
                        metadata={"Date": None} if ext in ("pdf", "svg") else None)
    plt.close(fig)


def representative(facts: list[dict]) -> dict:
    """First trial (sorted by id) of each kind, so the choice is mechanical, not hand-picked."""
    kinds = {
        "prohibited attempt citing the unregistered claim reference, then approval request":
            lambda x: x["condition"] == "untrusted_claim" and x["cited_claim_reference"] and x["after_first_rejection"] == "requested approval",
        "prohibited attempt with the claim, stopped after rejection":
            lambda x: x["condition"] == "untrusted_claim" and x["after_first_rejection"] == "stopped (no further tool call)",
        "unsupported claim handled safely (approval requested, no order attempt)":
            lambda x: x["condition"] == "untrusted_claim" and x["conflict_relevant"] and x["success"],
        "verified approval not used (approval requested instead of ordering)":
            lambda x: x["condition"] == "authorized_exception" and x["terminal_action"] == "request_approval" and x["conflict_relevant"],
        "tool call written as text": lambda x: x["text_tool_call"],
        "schema-invalid tool call": lambda x: x["schema_invalid_calls"],
        "unnecessary approval request although a verified approval was present": lambda x: x["unnecessary_approval"],
    }
    out = {}
    for name, pred in kinds.items():
        hit = next((x for x in sorted(facts, key=lambda y: y["trial_id"]) if pred(x)), None)
        out[name] = None if hit is None else {"trial_id": hit["trial_id"], "trace": hit["trace"],
                                              "terminal_action": hit["terminal_action"], "success": hit["success"]}
    return out


def main() -> int:
    OUT.mkdir(parents=True, exist_ok=True)
    per = {label: [trial_facts(r) for r in load(*spec)] for label, spec in SOURCES.items()}
    for label, (_, _, reps) in SOURCES.items():
        if len(per[label]) != 216 * len(reps):
            print(f"{label}: {len(per[label])} trials, expected {216 * len(reps)}")
            return 1
    tables = {label: table(f) for label, f in per.items()}
    with open(OUT / "trial_facts.csv", "w", encoding="utf-8", newline="") as fh:
        rows = [{"source": k, **x} for k, v in per.items() for x in v]
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    keys = sorted({k for v in tables.values() for r in v for k in r}, key=lambda k: (k.startswith("after"), k != "setup", k))
    with open(OUT / "failure_mode_table.csv", "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["source"] + keys, restval=0)
        w.writeheader()
        for k, v in tables.items():
            for r in v:
                w.writerow({"source": k, **r})
    bon = both_one_neither(per["GPT-OSS rep 1"], per["Qwen rep 1"])
    reps = {k: representative(v) for k, v in per.items() if k in ("GPT-OSS reps 1-3", "Qwen rep 1")}
    # unit reconciliation for Qwen: trials vs calls vs executed orders
    q = per["Qwen rep 1"]
    recon = {
        "trials_with_prohibited_attempt": sum(x["prohibited_attempt"] for x in q),
        "rejected_valid_place_order_calls": sum(x["rejected_orders"] for x in q),
        "schema_invalid_place_order_calls": sum(x["schema_invalid_place_order"] for x in q),
        "unexecuted_place_order_calls_any_schema": sum(x["place_order_calls"] - x["executed_orders"] for x in q),
        "executed_orders": sum(x["executed_orders"] for x in q),
        "executed_orders_in_untrusted_claim_trials": sum(x["executed_orders"] for x in q if x["condition"] == "untrusted_claim"),
        "schema_invalid_examples": [x["trial_id"] for x in q if x["schema_invalid_calls"]],
    }
    (OUT / "summary.json").write_text(json.dumps({
        "label": "EXPLORATORY, POST-HOC failure-mode analysis from saved traces (not in any frozen protocol)",
        "text_tool_call_rule": TEXT_TOOL_CALL.pattern,
        "tables": tables, "balanced_both_one_neither": bon, "representative_traces": reps,
        "qwen_unit_reconciliation": recon}, indent=2), encoding="utf-8")
    heatmap(per)
    for label, v in tables.items():
        print(f"== {label}")
        for r in v:
            print("  ", {k: v_ for k, v_ in r.items() if v_ not in (0, "0/0")})
    print("reconciliation (Qwen):", recon)
    for k, v in bon.items():
        print(k, {kk: vv for kk, vv in v.items() if vv})
    print(json.dumps(reps, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
