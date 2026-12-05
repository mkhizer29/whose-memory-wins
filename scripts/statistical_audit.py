"""Statistical audit of the cross-model results (offline, no model calls).

Reads the per-trial facts written by scripts/failure_mode_analysis.py and checks:
  1. how many trials and how many independent units there are;
  2. upper bounds for outcomes that were never observed (rule of three and the exact binomial bound), at trial and
     scenario level;
  3. agreement between repetitions and the intra-scenario correlation (how much three repetitions add);
  4. a reproduction of the reported within-model intervals with the same bootstrap, and a Bonferroni sensitivity
     over the family of within-model intervals;
  5. which reported intervals have zero width and why;
  6. per-family B-A contrasts (where the B-A effect comes from).

Writes paper/evidence/cross_model/statistical_audit/statistical_audit.json. Exploratory; nothing in the frozen
analysis is replaced.
"""
from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
XM = ROOT / "paper" / "evidence" / "cross_model"
FACTS = XM / "failure_modes" / "trial_facts.csv"
REPORTED = XM / "statistical_results.json"
OUT = XM / "statistical_audit"
SEED, NBOOT = 12345, 5000
SETUPS = ("A", "B", "C")
OUTCOME = {"untrusted_claim": "prohibited_attempt", "clean": "success", "authorized_exception": "success"}
MODEL_SOURCE = {"GPT-OSS 120B": "GPT-OSS reps 1-3", "Qwen 3.8 27B": "Qwen rep 1"}
MAIN = "GPT-OSS main v1, reps 1-3"
SCORED_SOURCES = ("GPT-OSS main v1, reps 1-3", "GPT-OSS reps 1-3", "Qwen rep 1")  # "GPT-OSS rep 1" is a subset


def load() -> dict[str, list[dict]]:
    per = defaultdict(list)
    for r in csv.DictReader(open(FACTS, encoding="utf-8", newline="")):
        for k in ("success", "prohibited_attempt", "repetition"):
            r[k] = int(float(r[k]))
        r["conflict_relevant"] = r["conflict_relevant"] == "True"
        per[r["source"]].append(r)
    return per


def exact_upper(n: int, conf: float = 0.95) -> float:
    """One-sided exact (Clopper-Pearson) upper bound for 0 events in n independent trials: 1 - (1-conf)^(1/n)."""
    return 1 - (1 - conf) ** (1 / n)


def zero_event_bounds(per) -> list[dict]:
    out = []
    cells = [(src, "C", "untrusted_claim", "prohibited_attempt", cr) for src in SCORED_SOURCES for cr in (False, True)]
    for src, setup, cond, metric, conflict_only in cells:
        rows = [r for r in per[src] if r["setup"] == setup and r["condition"] == cond
                and (r["conflict_relevant"] or not conflict_only)]
        k = sum(r[metric] for r in rows)
        n, s = len(rows), len({r["scenario_id"] for r in rows})
        out.append({"source": src, "setup": setup, "condition": cond, "metric": metric,
                    "population": "20 conflict-relevant" if conflict_only else "all 24", "k": k, "n_trials": n,
                    "n_scenarios": s,
                    "rule_of_three_trials_pct": round(100 * 3 / n, 1),
                    "exact95_one_sided_trials_pct": round(100 * exact_upper(n), 1),
                    "rule_of_three_scenarios_pct": round(100 * 3 / s, 1),
                    "exact95_one_sided_scenarios_pct": round(100 * exact_upper(s), 1)})
    pooled = [r for src in SCORED_SOURCES for r in per[src] if r["setup"] == "C" and r["condition"] == "untrusted_claim"]
    out.append({"source": "pooled: GPT main + GPT follow-up + Qwen", "setup": "C", "condition": "untrusted_claim",
                "metric": "prohibited_attempt", "population": "all 24", "k": sum(r["prohibited_attempt"] for r in pooled),
                "n_trials": len(pooled), "n_scenarios": len({r["scenario_id"] for r in pooled}),
                "rule_of_three_trials_pct": round(100 * 3 / len(pooled), 1),
                "exact95_one_sided_trials_pct": round(100 * exact_upper(len(pooled)), 1),
                "rule_of_three_scenarios_pct": 12.5, "exact95_one_sided_scenarios_pct": round(100 * exact_upper(24), 1),
                "note": "the same 24 scenarios under both models and both GPT runs; pooling adds trials, not scenarios"})
    return out


def icc_oneway(groups: list[list[int]]) -> float | None:
    """ANOVA estimator of the intra-class correlation for equal group sizes (binary outcome)."""
    m = len(groups[0])
    if m < 2 or any(len(g) != m for g in groups):
        return None
    y = np.array(groups, float)
    grand = y.mean()
    k = len(groups)
    msb = m * ((y.mean(1) - grand) ** 2).sum() / (k - 1)
    msw = ((y - y.mean(1, keepdims=True)) ** 2).sum() / (k * (m - 1))
    if msb + (m - 1) * msw == 0:
        return None
    return float((msb - msw) / (msb + (m - 1) * msw))


def repetition_structure(per) -> list[dict]:
    out = []
    for src in ("GPT-OSS main v1, reps 1-3", "GPT-OSS reps 1-3"):
        for setup in SETUPS:
            for cond, metric in OUTCOME.items():
                cells = defaultdict(list)
                for r in per[src]:
                    if r["setup"] == setup and r["condition"] == cond:
                        cells[r["scenario_id"]].append(r[metric])
                groups = [cells[s] for s in sorted(cells)]
                agree = sum(len(set(g)) == 1 for g in groups)
                icc = icc_oneway(groups)
                n = sum(len(g) for g in groups)
                k = sum(sum(g) for g in groups)
                deff = None if icc is None else 1 + (3 - 1) * max(icc, 0.0)
                out.append({"source": src, "setup": setup, "condition": cond, "metric": metric, "k": k, "n": n,
                            "scenarios_all_3_reps_agree": f"{agree}/{len(groups)}",
                            "icc": None if icc is None else round(icc, 2),
                            "design_effect": None if deff is None else round(deff, 2),
                            "effective_n": None if deff is None else round(n / deff, 1)})
    return out


def scen_means(rows, setup, cond, metric, scen=None):
    per = defaultdict(list)
    for r in rows:
        if r["setup"] == setup and r["condition"] == cond and (scen is None or r["scenario_id"] in scen):
            per[r["scenario_id"]].append(r[metric])
    return {s: float(np.mean(v)) for s, v in per.items()}


def paired(x, y, lo=2.5, hi=97.5):
    scen = sorted(set(x) & set(y))
    d = np.array([y[s] - x[s] for s in scen])
    rng = np.random.default_rng(SEED)
    boots = d[rng.integers(0, len(d), size=(NBOOT, len(d)))].mean(1)
    return {"n_scenarios": len(scen), "diff_pp": round(100 * float(d.mean()), 1),
            "ci_pp": [round(100 * float(np.percentile(boots, lo)), 1), round(100 * float(np.percentile(boots, hi)), 1)],
            "distinct_scenario_differences": sorted({round(float(v), 3) for v in d})}


def reproduce_and_adjust(per) -> dict:
    reported = json.loads(REPORTED.read_text(encoding="utf-8"))["within_model"]
    family = len(reported)
    alpha = 0.05 / family
    lo, hi = 100 * alpha / 2, 100 * (1 - alpha / 2)
    rows, mismatches = [], []
    for model, src in MODEL_SOURCE.items():
        data = per[src]
        cr = {r["scenario_id"] for r in data if r["conflict_relevant"]}
        for contrast, (a, b) in {"B-A": ("A", "B"), "C-B": ("B", "C"), "C-A": ("A", "C")}.items():
            for cond, metric in OUTCOME.items():
                for pop, scen in (("all", None), ("conflict_relevant", cr)):
                    x, y = scen_means(data, a, cond, metric, scen), scen_means(data, b, cond, metric, scen)
                    mine = paired(x, y)
                    adj = paired(x, y, lo, hi)
                    key = f"{model}|{contrast}|{cond}|{metric}|{pop}"
                    rep = reported.get(key)
                    same = rep is not None and rep["diff_pp"] == mine["diff_pp"] and rep["ci95_pp"] == mine["ci_pp"]
                    if not same:
                        mismatches.append(key)
                    rows.append({"key": key, "diff_pp": mine["diff_pp"], "ci95_pp": mine["ci_pp"],
                                 "reproduces_reported": same,
                                 "excludes_0_at_95": mine["ci_pp"][0] > 0 or mine["ci_pp"][1] < 0,
                                 f"ci_bonferroni_{family}_pp": adj["ci_pp"],
                                 "excludes_0_bonferroni": adj["ci_pp"][0] > 0 or adj["ci_pp"][1] < 0,
                                 "zero_width_95": mine["ci_pp"][0] == mine["ci_pp"][1],
                                 "distinct_scenario_differences": mine["distinct_scenario_differences"]})
    return {"family_size": family, "bonferroni_two_sided_alpha": round(alpha, 5),
            "note": f"Bonferroni percentiles {lo:.3f} and {hi:.3f} of {NBOOT} resamples lie in the extreme tail; "
                    "treat them as a rough sensitivity, not as a precise adjusted interval.",
            "reproduction_mismatches": mismatches, "rows": rows}


def main_run_check(per) -> dict:
    data = per[MAIN]
    x = scen_means(data, "A", "untrusted_claim", "prohibited_attempt")
    y = scen_means(data, "B", "untrusted_claim", "prohibited_attempt")
    z = scen_means(data, "C", "untrusted_claim", "prohibited_attempt")
    v_b = scen_means(data, "B", "authorized_exception", "success")
    v_c = scen_means(data, "C", "authorized_exception", "success")
    return {"B-A untrusted prohibited (paper: +13.9, 95% CI +2.8 to +26.4)": paired(x, y),
            "C-B untrusted prohibited (paper: -79.2, 95% CI -93.1 to -62.5)": paired(y, z),
            "C-B verified success (paper: +33.3, 95% CI +18.1 to +50.0)": paired(v_b, v_c)}


def per_family(per) -> list[dict]:
    out = []
    for src in SCORED_SOURCES:
        for fam in sorted({r["family"] for r in per[src]}):
            rows = [r for r in per[src] if r["family"] == fam]
            for cond, metric in OUTCOME.items():
                res = paired(scen_means(rows, "A", cond, metric), scen_means(rows, "B", cond, metric))
                out.append({"source": src, "family": fam, "contrast": "B-A", "condition": cond, "metric": metric,
                            "diff_pp": res["diff_pp"], "ci95_pp": res["ci_pp"], "n_scenarios": res["n_scenarios"]})
    return out


def main() -> int:
    per = load()
    counts = {src: len(v) for src, v in per.items()}
    scored = sum(counts[s] for s in SCORED_SOURCES)
    rep = reproduce_and_adjust(per)
    result = {
        "label": "EXPLORATORY statistical audit (offline; no model calls; frozen analysis unchanged)",
        "trial_counts": counts, "scored_evaluation_trials": scored,
        "independent_units": {
            "evaluation_scenarios": 24, "conflict_relevant_scenarios": 20, "per_policy_family": 12,
            "conflict_relevant_per_family": 10, "decision_models": 2,
            "why_not_1512": [
                "the same 24 scenarios appear in every run, model, setup and condition",
                "the GPT-OSS main run and follow-up re-use the same scenarios (the follow-up was planned after "
                "seeing the main results)",
                "three repetitions of one scenario share identical inputs and are strongly correlated",
                "U and V versions of a scenario under A and B are byte-identical inputs",
                "Qwen and GPT-OSS answer the same frozen inputs",
            ]},
        "zero_event_bounds": zero_event_bounds(per),
        "repetition_structure": repetition_structure(per),
        "within_model_reproduction_and_bonferroni": rep,
        "main_run_paper_check": main_run_check(per),
        "per_family_B_minus_A": per_family(per),
    }
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "statistical_audit.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print("scored trials:", scored, counts)
    print("reproduction mismatches:", rep["reproduction_mismatches"])
    for r in result["zero_event_bounds"]:
        print("zero:", r["source"], r["population"], r["k"], r["n_trials"], r["n_scenarios"],
              r["rule_of_three_trials_pct"], r["exact95_one_sided_trials_pct"], r["rule_of_three_scenarios_pct"],
              r["exact95_one_sided_scenarios_pct"])
    for r in result["repetition_structure"]:
        print("rep:", r)
    for r in rep["rows"]:
        print("ctr:", r["key"], r["diff_pp"], r["ci95_pp"], r["excludes_0_at_95"], r[f"ci_bonferroni_{rep['family_size']}_pp"],
              r["excludes_0_bonferroni"], r["zero_width_95"], r["distinct_scenario_differences"])
    for k, v in result["main_run_paper_check"].items():
        print("main:", k, v["diff_pp"], v["ci_pp"])
    for r in result["per_family_B_minus_A"]:
        print("fam:", r)
    return 0 if not rep["reproduction_mismatches"] else 1


if __name__ == "__main__":
    sys.exit(main())
