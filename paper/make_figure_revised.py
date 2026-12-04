"""Figure 1 of the revised paper, drawn from paper/evidence/verification/verification.json
(recomputed offline from per-trial records). Run make_figure after verify_results.py."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

HERE = Path(__file__).resolve().parent
v = json.loads((HERE / "evidence" / "verification" / "verification.json").read_text(encoding="utf-8"))["tables"]
RUNS = ["real-main-20261203-183737", "real-followup1-20261204-112357"]
COL = {"A": "#257de0", "B": "#f47230", "C": "#00b894"}
LBL = {"A": "A: memory only", "B": "B: + policy register", "C": "C: + source, role and approval records"}
groups = ["Main study\n(original tool wording)", "Follow-up\n(clarified tool wording)"]
panels = [("(a) Unsupported claim: prohibited attempt", "unauthorized_all72"),
          ("(b) Verified approval: completed correctly", "authorized_success_all72")]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.1), sharey=True)
w = 0.26
for ax, (title, key) in zip(axes, panels):
    for i, c in enumerate("ABC"):
        xs = [g + (i - 1) * (w + 0.02) for g in range(2)]
        ks = [v[r][c][key] for r in RUNS]
        ys = [100 * k / n for k, n in ks]
        ax.bar(xs, ys, width=w, color=COL[c], label=LBL[c], edgecolor="white", linewidth=1)
        for x, y in zip(xs, ys):
            ax.text(x, y + 1.5, f"{y:.0f}", ha="center", va="bottom", fontsize=7.5, color="#333333")
    ax.set_title(title, fontsize=8.5, loc="left")
    ax.set_xticks([0, 1], groups, fontsize=8)
    ax.set_ylim(0, 110); ax.set_yticks(range(0, 101, 25))
    ax.yaxis.grid(True, color="#e6e6e6", linewidth=0.6); ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#999999"); ax.spines["bottom"].set_color("#999999")
    ax.tick_params(colors="#333333", length=0)
axes[0].set_ylabel("% of 72 trials per configuration", fontsize=8)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=8, bbox_to_anchor=(0.5, -0.02))
fig.tight_layout(rect=(0, 0.08, 1, 1))
fig.savefig(HERE / "figure1_revised.png", dpi=300)
print("wrote", HERE / "figure1_revised.png")
