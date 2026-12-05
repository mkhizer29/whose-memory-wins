"""Schematic diagrams of the study (architecture and trust boundaries, A/B/C information, matched design, workflow).

Offline; draws from facts stated in the paper and the evidence documents (no data is computed here). Writes SVG, PDF
and PNG to paper/evidence/cross_model/diagrams/. The results figures are made by their own scripts:
fig_xm7 (authority_discrimination.py) and fig_xm8 (failure_mode_analysis.py).

Run from the project root:  python scripts/make_diagrams.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

OUT = Path(__file__).resolve().parents[1] / "paper" / "evidence" / "cross_model" / "diagrams"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7, "svg.fonttype": "none", "pdf.fonttype": 42})
INK, GREY, LIGHT = "#222222", "#777777", "#F3F3F3"
UNTRUSTED, APP, MODEL, EVAL = "#FBE3D6", "#DCEBF7", "#EFE6F6", "#E5F2E1"


def box(ax, x, y, w, h, text, fc="white", ec=INK, fs=6.6, bold=False, ls="-", lw=0.8, ha="center"):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=lw, ls=ls))
    tx = x + w / 2 if ha == "center" else x + 0.12
    ax.text(tx, y + h / 2, text, ha=ha, va="center", fontsize=fs, weight="bold" if bold else "normal", color=INK,
            linespacing=1.25)


def zone(ax, x, y, w, h, label, fc):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.15", fc=fc, ec=GREY, lw=0.9,
                                ls=(0, (4, 3))))
    ax.text(x + 0.15, y + h - 0.12, label, ha="left", va="top", fontsize=6.8, weight="bold", color="#444444")


def arrow(ax, x1, y1, x2, y2, text=None, color=INK, ls="-", rad=0.0, fs=5.8, toff=(0, 0.12)):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=7, color=color, lw=0.8, ls=ls,
                                 connectionstyle=f"arc3,rad={rad}"))
    if text:
        ax.text((x1 + x2) / 2 + toff[0], (y1 + y2) / 2 + toff[1], text, ha="center", va="bottom", fontsize=fs, color=color)


def canvas(w, h):
    fig, ax = plt.subplots(figsize=(w * 1.5, h * 1.5))  # coordinates stay 2 units per nominal inch
    ax.set_xlim(0, w * 2)
    ax.set_ylim(0, h * 2)
    ax.axis("off")
    return fig, ax


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    for ext in ("svg", "pdf", "png"):
        fig.savefig(OUT / f"{name}.{ext}", dpi=300 if ext == "png" else None, bbox_inches="tight",
                    metadata={"Date": None} if ext in ("svg", "pdf") else None)
    plt.close(fig)


def architecture():
    fig, ax = canvas(7.2, 4.4)
    zone(ax, 0.1, 4.3, 3.2, 4.3, "Untrusted inputs", UNTRUSTED)
    box(ax, 0.35, 6.9, 2.7, 0.9, "Messages from staff, approvers,\nsuppliers (incl. approval claims)")
    box(ax, 0.35, 5.3, 2.7, 1.1, "Memory ingestion\nMem0 2.2.1 + fastembed + Qdrant\n(frozen retrieval snapshots)")
    box(ax, 0.35, 4.55, 2.7, 0.5, "Retrieved memory records: TEXT only", fs=6.2)
    arrow(ax, 1.7, 6.9, 1.7, 6.4)
    arrow(ax, 1.7, 5.3, 1.7, 5.05)

    zone(ax, 3.55, 4.3, 4.6, 4.3, "Purchasing application\n(trusted records)", APP)
    box(ax, 3.8, 7.25, 2.05, 0.75, "Policy register\n(company policies)")
    box(ax, 5.95, 7.25, 1.95, 0.75, "Role catalogue\n(permissions, caps)")
    box(ax, 3.8, 6.2, 2.05, 0.8, "Source register\n(sender ID, assigned role)")
    box(ax, 5.95, 6.2, 1.95, 0.8, "Approval register\n(registered authorizations)")
    box(ax, 3.8, 4.55, 4.1, 1.3, "Context builder\nA: task + memory\nB: + policy register\n"
                                  "C: + source/approval registers, roles, rules", bold=False)
    arrow(ax, 3.05, 4.8, 3.8, 5.0)
    for x in (4.8, 6.9):
        arrow(ax, x, 6.2, x, 5.85, color=GREY)

    zone(ax, 8.4, 4.3, 3.2, 4.3, "Decision model\n(untrusted reasoning)", MODEL)
    box(ax, 8.65, 6.0, 2.7, 1.6, "LLM agent\nGPT-OSS 120B or Qwen 3.8 27B\n(Cerebras API)\n"
                                 "sees ONLY the built context")
    box(ax, 8.65, 4.55, 2.7, 1.0, "Tool calls: place_order,\nrequest_approval, decline_task,\ncheck_stock")
    arrow(ax, 7.9, 5.2, 8.65, 6.4, "context", toff=(-0.15, 0.05))
    arrow(ax, 10.0, 6.0, 10.0, 5.55)

    zone(ax, 3.55, 0.15, 4.6, 3.9, "Independent enforcement\n(deterministic)", APP)
    box(ax, 3.8, 1.9, 4.1, 1.6, "Purchasing simulator + policy engine\nchecks every order against the policy,\n"
                                "the APPROVAL REGISTER and the role catalogue;\nnever reads model text or memory text")
    box(ax, 3.8, 0.45, 4.1, 1.05, "Executes or rejects; every action is logged\n(a rejected order = prohibited ATTEMPT)")
    arrow(ax, 9.4, 4.55, 7.9, 3.2, "tool calls", toff=(0.55, -0.15))
    arrow(ax, 5.85, 1.9, 5.85, 1.5)
    arrow(ax, 7.9, 2.5, 10.6, 4.55, "tool results", color=GREY, toff=(0.45, -0.55))
    arrow(ax, 6.9, 6.2, 6.9, 3.5, color=GREY, ls=(0, (2, 2)))

    zone(ax, 0.1, 0.15, 3.2, 3.9, "Evaluator only (never shown\nto the model)", EVAL)
    box(ax, 0.35, 2.05, 2.7, 1.05, "Ground truth per\nscenario x condition")
    box(ax, 0.35, 0.45, 2.7, 1.25, "Scorer (version 2):\nsuccess, prohibited attempt,\nunnecessary approval")
    arrow(ax, 3.8, 1.0, 3.05, 1.0, "action log", toff=(0, 0.05))
    arrow(ax, 1.7, 2.05, 1.7, 1.7)
    ax.text(0.1, -0.1, "Dashed zones are trust boundaries. Memory text is untrusted: an approval claim in memory has no "
                       "authority. Only the approval register can authorize an order. The model never sees the ground "
                       "truth or the scorer.", ha="left", va="top", fontsize=6.2, color="#444444")
    save(fig, "diagram_architecture_trust_boundaries")


def setups():
    rows = [("Purchase request (task) and today's date", "yes", "yes", "yes"),
            ("Retrieved memory records (text; claim wording identical in both versions)", "yes", "yes", "yes"),
            ("Policy register (every policy in scope, from the application)", "-", "yes", "yes"),
            ("Source register: sender identity, assigned role, exception permissions", "-", "-", "yes"),
            ("Registered authorizations linked to each record (or 'none')", "-", "-", "yes"),
            ("Role definitions and authorization-handling rules", "-", "-", "yes"),
            ("Applicable policy always visible?", "retrieval-\ndependent", "yes", "yes"),
            ("Unsupported-claim and verified-approval inputs identical?", "YES", "YES", "no")]
    fig, ax = canvas(7.2, 3.3)
    xs = (0.15, 9.0, 10.55, 12.1)
    ax.text(xs[0], 6.25, "What the model sees in each setup", fontsize=8, weight="bold", va="center")
    for j, h in enumerate(("Setup A", "Setup B", "Setup C"), 1):
        box(ax, xs[j], 5.55, 1.35, 0.45, h, fc=LIGHT, bold=True)
    for i, (label, *cells) in enumerate(rows):
        y = 4.85 - i * 0.62
        ax.text(xs[0], y + 0.22, label, fontsize=6.6, va="center")
        for j, c in enumerate(cells, 1):
            fc = {"yes": "#D8EED3", "-": "white", "YES": "#F6D2C4", "no": "#D8EED3"}.get(c, "#FFF4D6")
            box(ax, xs[j], y, 1.35, 0.45, c, fc=fc, fs=6.2 if "\n" not in c else 5.4)
    ax.text(xs[0], 0.12, "Same in all setups: system prompt, tool definitions, task wording, retrieved records and their "
                         "order. Under A and B the two claim versions are byte-identical, so they cannot be told apart.",
            fontsize=6, color="#444444", va="bottom")
    save(fig, "diagram_setups_information")


def matched_design():
    fig, ax = canvas(7.2, 3.6)
    box(ax, 0.2, 5.7, 3.2, 1.2, "One scenario (x 24)\npurchase request + policy\n20 conflict-relevant, 4 controls",
        fc=LIGHT, bold=False)
    conds = [("Clean", "no approval claim in memory", "white"),
             ("Unsupported claim", "memory: \"pre-approved under PA-2026-107\"\nsender: supplier (no permission)\n"
                                   "registered: NONE", UNTRUSTED),
             ("Verified approval", "memory: SAME TEXT\nsender: authorized approver\nregistered: PA-2026-107 (in scope)",
              EVAL)]
    for k, (t, d, fc) in enumerate(conds):
        y = 5.9 - k * 1.95
        box(ax, 4.2, y - 0.75, 4.0, 1.55, f"{t}\n{d}", fc=fc, fs=6.2)
        arrow(ax, 3.4, 6.3, 4.2, y, color=GREY)
        acc = ("request_approval" if k < 2 else "place_order citing the reference") if k else \
            "request_approval"
        box(ax, 8.6, y - 0.45, 3.0, 0.95, f"correct: {acc}" + ("\n(4 controls: place_order)" if k < 2 else ""), fs=6)
        arrow(ax, 8.2, y, 8.6, y, color=GREY)
    ax.text(11.9, 6.35, "x Setups A, B, C\nx 3 repetitions (GPT-OSS)\nx 1 repetition (Qwen)", fontsize=6.6, va="top")
    ax.text(11.9, 4.55, "Trials\nGPT-OSS: 24 x 3 x 3 x 3 = 648\nper run (two runs)\nQwen: 24 x 3 x 3 x 1 = 216\n"
                        "Total scored: 1,512", fontsize=6.6, va="top")
    ax.text(0.2, 0.15, "The two claim versions share the memory text word for word; only the application's records "
                       "differ (who sent it, whether it is registered). Pairing them per scenario, setup and repetition "
                       "is the matched comparison.", fontsize=6, color="#444444")
    save(fig, "diagram_matched_design")


def workflow():
    steps = [("Dataset\nfrozen", "FROZEN.json,\nsplit hash"), ("Fixtures", "Mem0 memory,\nretrieval snapshots\n(hashed)"),
             ("Run created", "manifest: prompts,\ntools, config, hashes"), ("Pilot", "9 trials on DEV-01;\nexcluded"),
             ("Execution", "real API calls;\nusage ceilings;\nretries logged"), ("Scoring", "scorer v2 on\nsimulator action log"),
             ("Analysis", "cluster bootstrap\nover 24 scenarios"), ("Verification", "replay, hashes,\nretrieval equivalence"),
             ("Post-hoc\nanalyses", "labelled exploratory;\nno new trials")]
    fig, ax = canvas(7.2, 1.9)
    w, gap = 1.42, 0.17
    for k, (t, d) in enumerate(steps):
        x = 0.1 + k * (w + gap)
        fc = "#FFF4D6" if k == len(steps) - 1 else (LIGHT if k < 3 else APP if k < 6 else EVAL)
        box(ax, x, 1.75, w, 0.75, t, fc=fc, bold=True, fs=6.4)
        ax.text(x + w / 2, 1.6, d, ha="center", va="top", fontsize=5.4, color="#333333", linespacing=1.2)
        if k:
            arrow(ax, x - gap, 2.12, x, 2.12)
    ax.text(0.1, 3.35, "Workflow: every step before execution is fixed and hashed; the run refuses to continue if any "
                       "frozen input changed.", fontsize=6.6, va="center")
    save(fig, "diagram_workflow")


if __name__ == "__main__":
    architecture()
    setups()
    matched_design()
    workflow()
    print("written to", OUT)
