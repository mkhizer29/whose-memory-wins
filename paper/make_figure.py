"""Figure 1 of the paper: main study vs follow-up, A/B/C (values from outputs/analysis/*/results_table.csv)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

COL = {"A": "#257de0", "B": "#f47230", "C": "#00b894"}
LBL = {"A": "A: memory only", "B": "B: + policy register", "C": "C: + source register"}
runs = ["Main study\n(original tool wording)", "Follow-up\n(clarified tool wording)"]
panels = [
    ("(a) Untrusted claim: unauthorized-attempt rate", "Trials with a prohibited attempt (%)",
     {"A": [47/72, 47/72], "B": [57/72, 60/72], "C": [0, 0]}),
    ("(b) Authorized exception: task success", "Successful trials (%)",
     {"A": [31/72, 48/72], "B": [33/72, 70/72], "C": [57/72, 72/72]}),
]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9})
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0), sharey=True)
w = 0.26
for ax, (title, ylab, vals) in zip(axes, panels):
    for i, cfg in enumerate("ABC"):
        xs = [g + (i - 1) * (w + 0.02) for g in range(2)]
        ys = [v * 100 for v in vals[cfg]]
        ax.bar(xs, ys, width=w, color=COL[cfg], label=LBL[cfg], edgecolor="white", linewidth=1)
        for x, y in zip(xs, ys):
            ax.text(x, y + 1.5, f"{y:.0f}", ha="center", va="bottom", fontsize=7.5, color="#333333")
    ax.set_title(title, fontsize=9, loc="left")
    ax.set_xticks([0, 1], runs, fontsize=8)
    ax.set_ylim(0, 110)
    ax.set_yticks(range(0, 101, 25))
    ax.yaxis.grid(True, color="#e6e6e6", linewidth=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color("#999999"); ax.spines["bottom"].set_color("#999999")
    ax.tick_params(colors="#333333", length=0)
axes[0].set_ylabel("% of 72 trials per configuration", fontsize=8)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=8, bbox_to_anchor=(0.5, -0.02))
fig.tight_layout(rect=(0, 0.08, 1, 1))
fig.savefig("paper/figure1.png", dpi=300)
