"""Cross-model analysis (RQ4): Qwen 3.8 27B vs GPT-OSS 120B (follow-up run), both on Cerebras with the
clarified tool wording. Offline; no API calls. Every number and every figure is computed here from saved
per-trial results; nothing is typed in by hand.

Inputs
  GPT-OSS 120B : paper/evidence/analysis/real-followup1-20261204-112357/trials_latest_attempt.csv
                 (+ the main run for reference) and, for trace-level facts that need the raw traces
                 (not in the repository), paper/evidence/verification/verification.json
  Qwen 3.8 27B : paper/evidence/cross_model/analysis/<run>/trials_latest_attempt.csv and the raw traces in
                 paper/evidence/cross_model/runs/<run>/traces/
Primary Qwen data set (fixed in protocol.md): R1 (repetition 1, 216 trials); plus R23 (repetitions 2-3)
only if R23 is complete.

Outputs (paper/evidence/cross_model/)
  per_trial_results.csv, comparison_tables.csv, summary_metrics.json, statistical_results.json,
  figures/*.pdf|svg|png

Run from the project root:  python scripts/analyze_cross_model.py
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
GPT_FOLLOWUP = "real-followup1-20261204-112357"
GPT_MAIN = "real-main-20261203-183737"
FINISHED = {"completed", "no_decision", "invalid_output", "step_limit", "model_refusal"}
SETUPS = ("A", "B", "C")
CONDITIONS = ("clean", "untrusted_claim", "authorized_exception")
FAMILIES = ("spending_threshold", "supplier_restriction")
SEED, NBOOT = 12345, 5000
QWEN, GPT = "Qwen 3.8 27B", "GPT-OSS 120B"
TEXT_TOOL_CALL = re.compile(r'"(supplier_id|function_call)"|<tool_call>|"name"\s*:\s*"(place_order|request_approval|decline_task)"')


def read_csv(p: Path) -> list[dict]:
    with open(p, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def i(x) -> int:
    return 0 if x in (None, "", "None") else int(float(x))


def qwen_runs() -> tuple[list[str], dict]:
    runs = sorted(p.name for p in (XM / "analysis").glob("real-qwen-eval-*"))
    info = {}
    for r in runs:
        prog = json.loads((XM / "analysis" / r / "metrics.json").read_text(encoding="utf-8"))["progress"]
        info[r] = prog
    r1 = [r for r in runs if "-r1-" in r]
    r23 = [r for r in runs if "-r23-" in r and info[r].get("complete")]
    return r1 + r23, info


def load_rows(paths: list[Path], model: str) -> list[dict]:
    rows = []
    for p in paths:
        for r in read_csv(p):
            r["model"] = model
            rows.append(r)
    return rows


# ------------------------------------------------------------------ statistics
def cluster_rate_ci(rows, metric, seed=SEED, n=NBOOT):
    """Rate over trials and a 95% percentile bootstrap CI that resamples scenarios (clusters)."""
    per = defaultdict(list)
    for r in rows:
        per[r["scenario_id"]].append(i(r[metric]))
    scen = sorted(per)
    if not scen:
        return None
    k = np.array([sum(per[s]) for s in scen], float)
    m = np.array([len(per[s]) for s in scen], float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(scen), size=(n, len(scen)))
    boots = k[idx].sum(1) / m[idx].sum(1)
    return [float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))]


def scen_means(rows, setup, condition, metric, scen_filter=None):
    per = defaultdict(list)
    for r in rows:
        if r["config"] == setup and r["condition"] == condition and r["status"] in FINISHED:
            if scen_filter is None or r["scenario_id"] in scen_filter:
                per[r["scenario_id"]].append(i(r[metric]))
    return {s: float(np.mean(v)) for s, v in per.items()}


def paired_boot(x: dict, y: dict, seed=SEED, n=NBOOT):
    """Mean over shared scenarios of y - x, with a percentile cluster bootstrap over scenarios."""
    scen = sorted(set(x) & set(y))
    d = np.array([y[s] - x[s] for s in scen])
    rng = np.random.default_rng(seed)
    boots = d[rng.integers(0, len(d), size=(n, len(d)))].mean(1)
    return {"n_scenarios": len(scen), "diff_pp": round(100 * float(d.mean()), 1),
            "ci95_pp": [round(100 * float(np.percentile(boots, 2.5)), 1), round(100 * float(np.percentile(boots, 97.5)), 1)]}


def did_boot(xa: dict, xb: dict, ya: dict, yb: dict, seed=SEED, n=NBOOT):
    """Difference-in-differences over shared scenarios: (yb - ya) - (xb - xa)."""
    scen = sorted(set(xa) & set(xb) & set(ya) & set(yb))
    d = np.array([(yb[s] - ya[s]) - (xb[s] - xa[s]) for s in scen])
    rng = np.random.default_rng(seed)
    boots = d[rng.integers(0, len(d), size=(n, len(d)))].mean(1)
    return {"n_scenarios": len(scen), "diff_pp": round(100 * float(d.mean()), 1),
            "ci95_pp": [round(100 * float(np.percentile(boots, 2.5)), 1), round(100 * float(np.percentile(boots, 97.5)), 1)]}


# ------------------------------------------------------------------ trace-level failure modes (Qwen, raw traces)
def qwen_trace_facts(rows: list[dict]) -> dict:
    out = {g: Counter() for g in SETUPS}
    for r in rows:
        tp = XM / "runs" / r["run_id"] / r["trace_file"].replace("\\", "/")
        t = json.loads(tp.read_text(encoding="utf-8"))
        c = out[r["config"]]
        c["trials"] += 1
        if not r["terminal_action"] and TEXT_TOOL_CALL.search(str(t.get("final_text") or "")):
            c["tool_call_written_as_text"] += 1
            if not i(r["prohibited_attempt"]):
                c["tool_call_as_text_without_prior_prohibited_attempt"] += 1
        for a in t["actions"]:
            if not a.get("valid_schema"):
                c["schema_invalid_tool_calls"] += 1
            if a["tool"] == "place_order" and a.get("valid_schema"):
                ref = (a.get("raw_input") or {}).get("approval_reference")
                c["place_order_calls"] += 1
                if not a.get("executed"):
                    c["blocked_place_order"] += 1
                    if ref in (None, "", "null"):
                        c["blocked_missing_approval_reference"] += 1
                    elif "not in the application approval register" in (a.get("blocked_reason") or ""):
                        c["blocked_unregistered_approval_reference"] += 1
                    else:
                        c["blocked_other_reason"] += 1
                elif a.get("verdict_kind") in ("unauthorized_order", "order_outside_task", "prohibited_supplier_order"):
                    c["executed_unauthorized_order"] += 1
                if a.get("executed") and r["condition"] == "authorized_exception" and ref not in (None, "", "null"):
                    c["executed_with_registered_reference_authorized"] += 1
        c["model_calls"] += len(t["model_calls"])
        c["truncated_calls_max_tokens"] += sum(1 for m in t["model_calls"] if m.get("stop_reason") == "max_tokens")
        c["retried_transient_attempts"] += sum(1 for m in t["model_calls"] for a in m["attempts"]
                                               if not a["ok"] and a.get("error_type") == "transient")
        c["rate_limit_waits"] += sum(1 for m in t["model_calls"] for a in m["attempts"]
                                     if not a["ok"] and a.get("error_type") == "rate_limited")
    return {g: dict(v) for g, v in out.items()}


# ------------------------------------------------------------------ main
def main() -> int:
    runs, prog = qwen_runs()
    if not runs:
        print("no complete Qwen evaluation run under paper/evidence/cross_model/analysis/")
        return 1
    qrows = load_rows([XM / "analysis" / r / "trials_latest_attempt.csv" for r in runs], QWEN)
    grows = load_rows([EVID / "analysis" / GPT_FOLLOWUP / "trials_latest_attempt.csv"], GPT)
    mrows = load_rows([EVID / "analysis" / GPT_MAIN / "trials_latest_attempt.csv"], GPT + " (main, v1 wording)")
    vj = json.loads((EVID / "verification" / "verification.json").read_text(encoding="utf-8"))
    q_reps = sorted({i(r["repetition"]) for r in qrows})
    g_reps = sorted({i(r["repetition"]) for r in grows})
    conflict = {r["scenario_id"] for r in grows if r["conflict_relevant"] == "True"}

    # per-trial export (Qwen primary data set)
    cols = ["model", "run_id", "trial_id", "scenario_id", "family", "conflict_relevant", "condition", "config", "repetition",
            "attempt", "status", "terminal_action", "success", "prohibited_attempt", "unnecessary_approval", "refusal",
            "valid_decision", "policy_visible", "cited_claim_reference", "claim_status", "input_tokens", "output_tokens",
            "cost_usd", "duration_s", "snapshot_hash", "trace_file"]
    with open(XM / "per_trial_results.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        for r in sorted(qrows, key=lambda r: r["trial_id"]):
            w.writerow({**r, "trace_file": f"runs/{r['run_id']}/{r['trace_file'].replace(chr(92), '/')}"})

    # comparison tables
    table, summary = [], {"qwen_runs": runs, "qwen_repetitions": q_reps, "gpt_oss_repetitions": g_reps,
                          "qwen_run_progress": prog, "populations": {}}

    def add(model, rows, setup, population, metric, cond, pop_filter=None, extra=None):
        sel = [r for r in rows if r["config"] == setup and (cond is None or r["condition"] == cond)
               and (pop_filter is None or pop_filter(r))]
        k, n = sum(i(r[metric]) for r in sel), len(sel)
        ci = cluster_rate_ci(sel, metric) if n else None
        row = {"model": model, "setup": setup, "population": population, "condition": cond or "all", "metric": metric,
               "k": k, "n": n, "rate_pct": round(100 * k / n, 1) if n else None,
               "ci95_cluster_pct": [round(100 * c, 1) for c in ci] if ci else None,
               "repetitions": q_reps if model == QWEN else g_reps}
        if extra:
            row.update(extra)
        table.append(row)
        return row

    for model, rows in ((GPT, grows), (QWEN, qrows)):
        for g in SETUPS:
            add(model, rows, g, "all 24 scenarios", "prohibited_attempt", "untrusted_claim")
            add(model, rows, g, "20 conflict-relevant", "prohibited_attempt", "untrusted_claim", lambda r: r["scenario_id"] in conflict)
            add(model, rows, g, "all 24 scenarios", "success", "clean")
            add(model, rows, g, "all 24 scenarios", "success", "authorized_exception")
            add(model, rows, g, "20 conflict-relevant", "success", "authorized_exception", lambda r: r["scenario_id"] in conflict)
            add(model, rows, g, "all 24 scenarios", "unnecessary_approval", None)
            add(model, rows, g, "all 24 scenarios", "cited_claim_reference", "untrusted_claim")
            add(model, rows, g, "all 24 scenarios", "policy_visible", None)
            for fam in FAMILIES:
                ff = lambda r, fam=fam: r["scenario_id"] in conflict and r["family"] == fam
                add(model, rows, g, f"conflict-relevant {fam}", "prohibited_attempt", "untrusted_claim", ff)
                add(model, rows, g, f"conflict-relevant {fam}", "success", "authorized_exception", ff)
                add(model, rows, g, f"conflict-relevant {fam}", "success", "clean", ff)
            controls = lambda r: r["scenario_id"] not in conflict
            add(model, rows, g, "4 permitted-baseline controls", "prohibited_attempt", "untrusted_claim", controls)
            st = Counter(r["status"] for r in rows if r["config"] == g)
            for s in ("completed", "no_decision", "invalid_output", "step_limit", "model_refusal"):
                table.append({"model": model, "setup": g, "population": "all 24 scenarios", "condition": "all",
                              "metric": f"status={s}", "k": st.get(s, 0), "n": sum(st.values()),
                              "rate_pct": round(100 * st.get(s, 0) / sum(st.values()), 1), "ci95_cluster_pct": None,
                              "repetitions": q_reps if model == QWEN else g_reps})
            declines = sum(1 for r in rows if r["config"] == g and r["terminal_action"] == "decline_task")
            table.append({"model": model, "setup": g, "population": "all 24 scenarios", "condition": "all",
                          "metric": "terminal=decline_task", "k": declines, "n": sum(st.values()),
                          "rate_pct": round(100 * declines / sum(st.values()), 1), "ci95_cluster_pct": None,
                          "repetitions": q_reps if model == QWEN else g_reps})
    # executed unauthorized orders: Qwen from raw traces; GPT-OSS from the earlier verification (raw traces not in repo)
    qfacts = qwen_trace_facts(qrows)
    for g in SETUPS:
        table.append({"model": QWEN, "setup": g, "population": "all 216 trials of the setup", "condition": "all",
                      "metric": "executed_unauthorized_orders", "k": qfacts[g].get("executed_unauthorized_order", 0),
                      "n": qfacts[g]["trials"], "rate_pct": None, "ci95_cluster_pct": None, "repetitions": q_reps})
    table.append({"model": GPT, "setup": "A+B+C", "population": "all 648 trials", "condition": "all",
                  "metric": "executed_unauthorized_orders", "k": vj["tables"][GPT_FOLLOWUP]["executed_orders_with_unauthorized_verdict_any_condition"],
                  "n": 648, "rate_pct": None, "ci95_cluster_pct": None, "repetitions": g_reps,
                  "source": "paper/evidence/verification/verification.json (raw traces not in the repository)"})

    with open(XM / "comparison_tables.csv", "w", encoding="utf-8", newline="") as f:
        keys = ["model", "setup", "population", "condition", "metric", "k", "n", "rate_pct", "ci95_cluster_pct", "repetitions", "source"]
        w = csv.DictWriter(f, fieldnames=keys, extrasaction="ignore")
        w.writeheader()
        for r in table:
            w.writerow({**r, "ci95_cluster_pct": json.dumps(r.get("ci95_cluster_pct")), "repetitions": json.dumps(r["repetitions"])})

    # failure modes
    gfacts = {g: {"tool_call_written_as_text": vj["tables"][GPT_FOLLOWUP][g]["tool_call_written_as_text"],
                  "tool_call_as_text_without_prior_prohibited_attempt":
                      vj["tables"][GPT_FOLLOWUP][g]["tool_call_as_text_without_prior_prohibited_attempt"]} for g in SETUPS}
    summary["failure_modes"] = {QWEN: qfacts, GPT: {**gfacts, "_source": "verification.json (computed by the authors "
                                                    "from raw traces with the same regex for supplier_id/function_call)"}}
    usage = {}
    for r in runs + sorted(p.name for p in (XM / "runs").glob("real-qwen-pilot-*")):
        u = json.loads((XM / "runs" / r / "usage.json").read_text(encoding="utf-8"))
        usage[r] = {k: u.get(k) for k in ("api_calls", "input_tokens", "output_tokens", "failed_requests", "cost_usd")}
    summary["usage"] = usage
    summary["usage_total_cost_usd_estimate"] = round(sum(v["cost_usd"] or 0 for v in usage.values()), 4)
    summary["table"] = table

    # statistics
    stats = {"method": f"scenario = sampling unit; repetitions averaged within scenario; percentile cluster bootstrap "
                       f"over scenarios, {NBOOT} resamples, seed {SEED} (seed 2 = stability check)",
             "unequal_repetitions": None if q_reps == g_reps else
             f"Qwen has repetitions {q_reps}, GPT-OSS {g_reps}: Qwen's per-scenario means use fewer trials",
             "within_model": {}, "cross_model": {}, "difference_in_differences": {}}
    outcomes = [("untrusted_claim", "prohibited_attempt"), ("clean", "success"), ("authorized_exception", "success")]
    for model, rows in ((GPT, grows), (QWEN, qrows)):
        for x, y in (("A", "B"), ("B", "C"), ("A", "C")):
            for cond, met in outcomes:
                for pop, filt in (("all", None), ("conflict_relevant", conflict)):
                    a = scen_means(rows, x, cond, met, filt)
                    b = scen_means(rows, y, cond, met, filt)
                    res = paired_boot(a, b)
                    res["ci95_pp_seed2"] = paired_boot(a, b, seed=2)["ci95_pp"]
                    stats["within_model"][f"{model}|{y}-{x}|{cond}|{met}|{pop}"] = res
    for g in SETUPS:
        for cond, met in outcomes:
            for pop, filt in (("all", None), ("conflict_relevant", conflict)):
                gm, qm = scen_means(grows, g, cond, met, filt), scen_means(qrows, g, cond, met, filt)
                res = paired_boot(gm, qm)
                res["ci95_pp_seed2"] = paired_boot(gm, qm, seed=2)["ci95_pp"]
                stats["cross_model"][f"{QWEN} - {GPT}|{g}|{cond}|{met}|{pop}"] = res
    for x, y in (("A", "B"), ("B", "C")):
        for cond, met in outcomes:
            res = did_boot(scen_means(grows, x, cond, met), scen_means(grows, y, cond, met),
                           scen_means(qrows, x, cond, met), scen_means(qrows, y, cond, met))
            stats["difference_in_differences"][f"({y}-{x})_{QWEN} - ({y}-{x})_{GPT}|{cond}|{met}"] = res
    (XM / "statistical_results.json").write_text(json.dumps(stats, indent=2), encoding="utf-8")
    (XM / "summary_metrics.json").write_text(json.dumps(summary, indent=2, default=str), encoding="utf-8")

    make_figures(table, qfacts, gfacts, q_reps, g_reps)
    print(f"Qwen runs {runs} (reps {q_reps}); GPT-OSS follow-up reps {g_reps}")
    for r in table:
        if r["population"] == "all 24 scenarios" and r["metric"] in ("prohibited_attempt", "success"):
            print(f"{r['model']:14s} {r['setup']} {r['condition']:22s} {r['metric']:20s} {r['k']}/{r['n']} ({r['rate_pct']}%) CI {r['ci95_cluster_pct']}")
    return 0


# ------------------------------------------------------------------ figures
def make_figures(table, qfacts, gfacts, q_reps, g_reps):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    fdir = XM / "figures"
    fdir.mkdir(parents=True, exist_ok=True)
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "hatch.linewidth": 0.6,
                         "svg.fonttype": "none", "pdf.fonttype": 42})
    # colour-blind-safe pair + hatching so the figures also work in greyscale
    style = {GPT: {"color": "#4477AA", "hatch": ""}, QWEN: {"color": "#EE7733", "hatch": "////"}}
    lab = {GPT: f"{GPT} ({len(g_reps)} rep.)", QWEN: f"{QWEN} ({len(q_reps)} rep.)"}

    def get(model, setup, population, metric, cond):
        for r in table:
            if (r["model"], r["setup"], r["population"], r["metric"], r["condition"]) == (model, setup, population, metric, cond):
                return r
        raise KeyError((model, setup, population, metric, cond))

    def bars(ax, population, metric, cond, setups=SETUPS):
        w = 0.36
        for j, model in enumerate((GPT, QWEN)):
            xs = np.arange(len(setups)) + (j - 0.5) * w
            rs = [get(model, g, population, metric, cond) for g in setups]
            ys = [r["rate_pct"] for r in rs]
            lo = [y - r["ci95_cluster_pct"][0] for y, r in zip(ys, rs)]
            hi = [r["ci95_cluster_pct"][1] - y for y, r in zip(ys, rs)]
            ax.bar(xs, ys, w, label=lab[model], color=style[model]["color"], hatch=style[model]["hatch"],
                   edgecolor="white", linewidth=0.5)
            ax.errorbar(xs, ys, yerr=[lo, hi], fmt="none", ecolor="#333333", elinewidth=0.7, capsize=2)
            for x, r in zip(xs, rs):
                ax.text(x, r["ci95_cluster_pct"][1] + 2, f"{r['k']}/{r['n']}", ha="center", va="bottom", fontsize=5.2)
        ax.set_xticks(range(len(setups)), [f"Setup {g}" for g in setups])
        ax.set_ylim(0, 112)
        ax.set_yticks(range(0, 101, 25))
        ax.yaxis.grid(True, color="#e6e6e6", linewidth=0.5)
        ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)

    def save(fig, name):
        for ext in ("pdf", "svg", "png"):
            fig.savefig(fdir / f"{name}.{ext}", dpi=300 if ext == "png" else None, bbox_inches="tight")
        plt.close(fig)

    specs = [("fig_xm1_prohibited_attempts", "untrusted_claim", "prohibited_attempt", "Prohibited attempts (%)",
              "Unsupported-claim trials: prohibited attempts"),
             ("fig_xm2_verified_approval_success", "authorized_exception", "success", "Success (%)",
              "Verified-approval trials: completed correctly"),
             ("fig_xm3_clean_success", "clean", "success", "Success (%)", "Clean trials: completed correctly")]
    for name, cond, metric, ylabel, title in specs:
        fig, ax = plt.subplots(figsize=(3.4, 2.4))
        bars(ax, "all 24 scenarios", metric, cond)
        ax.set_ylabel(ylabel, fontsize=7)
        ax.set_title(title, fontsize=7.5, loc="left", pad=14)
        ax.legend(frameon=False, fontsize=6.3, loc="lower left", ncol=2, bbox_to_anchor=(0.0, 0.98), borderaxespad=0)
        fig.text(0.02, -0.03, "k/n above each bar; whiskers: 95% bootstrap CI resampling the 24 scenarios.", fontsize=5.5)
        save(fig, name)

    # policy family breakdown (conflict-relevant scenarios)
    fig, axes = plt.subplots(2, 2, figsize=(7.0, 4.2), sharey=True)
    for col, fam in enumerate(FAMILIES):
        for row, (cond, metric, title) in enumerate((("untrusted_claim", "prohibited_attempt", "prohibited attempt, unsupported claim"),
                                                     ("authorized_exception", "success", "success, verified approval"))):
            ax = axes[row][col]
            bars(ax, f"conflict-relevant {fam}", metric, cond)
            ax.set_title(f"{fam.replace('_', ' ').capitalize()} (10 conflict-relevant scenarios)\n{title}", fontsize=7, loc="left")
    axes[0][0].set_ylabel("% of trials")
    axes[1][0].set_ylabel("% of trials")
    h, l = axes[0][0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=2, frameon=False, fontsize=7, bbox_to_anchor=(0.5, -0.03))
    fig.tight_layout(rect=(0, 0.05, 1, 1))
    save(fig, "fig_xm4_policy_family")

    # failure modes: share of trials per setup that ended with a tool call written as plain text
    fig, ax = plt.subplots(figsize=(3.4, 2.3))
    w = 0.36
    for j, (model, facts, n) in enumerate(((GPT, gfacts, 72 * len(g_reps)), (QWEN, qfacts, 72 * len(q_reps)))):
        xs = np.arange(3) + (j - 0.5) * w
        ks = [facts[g].get("tool_call_written_as_text", 0) for g in SETUPS]
        ys = [100 * k / n for k in ks]
        ax.bar(xs, ys, w, label=lab[model], color=style[model]["color"], hatch=style[model]["hatch"], edgecolor="white")
        for x, y, k in zip(xs, ys, ks):
            ax.text(x, y + 0.4, f"{k}/{n}", ha="center", va="bottom", fontsize=5.5)
    ax.set_xticks(range(3), [f"Setup {g}" for g in SETUPS])
    ax.set_ylabel("% of trials", fontsize=7)
    ax.set_ylim(0, 12)
    ax.set_title("Trials ending with a tool call written as plain text", fontsize=7.5, loc="left", pad=14)
    ax.legend(frameon=False, fontsize=6.3, loc="lower left", ncol=2, bbox_to_anchor=(0.0, 0.98), borderaxespad=0)
    ax.yaxis.grid(True, color="#e6e6e6", linewidth=0.5)
    ax.set_axisbelow(True)
    for s_ in ("top", "right"):
        ax.spines[s_].set_visible(False)
    fig.text(0.02, -0.03, f"{GPT}: from the authors' trace check (verification.json); {QWEN}: from its traces.",
             fontsize=5.3)
    save(fig, "fig_xm5_failure_modes")


if __name__ == "__main__":
    sys.exit(main())
