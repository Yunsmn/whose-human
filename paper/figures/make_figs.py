"""Figures 4 and 5 of the paper. Values from results/ablation.txt (python -m linking.ablation).

Usage, from the paper/ folder: python figures/make_figs.py
"""

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

plt.rcParams.update(
    {"font.family": "serif", "font.size": 8, "axes.spines.top": False, "axes.spines.right": False}
)
INK, RUST, BLUE, GREY = "#14213D", "#B7410E", "#1D4ED8", "#9AA3B2"

# Figure 4: ablation and baselines (test B-cubed F1, mean and sd over five splits)
ABLATION = [
    ("Selected model", 0.776, 0.026, RUST),
    ("  without ports", 0.760, 0.043, RUST),
    ("  without tool versions", 0.619, 0.088, RUST),
    ("  without both", 0.616, 0.054, RUST),
    ("Same-IP rule", 0.601, 0.004, BLUE),
    ("One cluster for all", 0.527, 0.0, GREY),
    ("Every session alone", 0.273, 0.0, GREY),
]

# Figure 5: hard slices, share of pairs linked by the selected model and by the IP rule
GROUPS = [
    "C\nnew\nnetwork",
    "C\nsame\naddress",
    "B\nacross\nthe VPN",
    "B\nsame\naddress",
    "different\nusers,\nshared IP",
]
MODEL = [0.89, 0.89, 0.42, 0.76, 0.27]
IP_RULE = [0.00, 1.00, 0.00, 1.00, 1.00]


def ablation_figure(path: str = "figures/ablation.pdf") -> None:
    fig, ax = plt.subplots(figsize=(3.35, 2.1))
    y = list(range(len(ABLATION)))[::-1]
    ax.barh(
        y,
        [r[1] for r in ABLATION],
        xerr=[r[2] for r in ABLATION],
        color=[r[3] for r in ABLATION],
        height=0.62,
        error_kw={"elinewidth": 0.8, "capsize": 2, "ecolor": INK},
    )
    ax.set_yticks(y)
    ax.set_yticklabels([r[0] for r in ABLATION])
    for yi, row in zip(y, ABLATION, strict=True):
        ax.text(row[1] + row[2] + 0.015, yi, f"{row[1]:.2f}", va="center", color=INK)
    ax.set_xlim(0, 1.0)
    ax.set_xlabel("B-cubed F1 on held-out test sessions")
    fig.tight_layout(pad=0.3)
    fig.savefig(path)


def slices_figure(path: str = "figures/slices.pdf") -> None:
    fig, ax = plt.subplots(figsize=(3.35, 2.25))
    x = list(range(len(GROUPS)))
    width = 0.38
    ax.bar([i - width / 2 for i in x], IP_RULE, width, color=BLUE, label="Same-IP rule")
    ax.bar([i + width / 2 for i in x], MODEL, width, color=RUST, label="Selected model")
    for i, (model, rule) in enumerate(zip(MODEL, IP_RULE, strict=True)):
        ax.text(i + width / 2, model + 0.02, f"{model:.2f}", ha="center", color=INK, fontsize=7)
        ax.text(i - width / 2, rule + 0.02, f"{rule:.0f}", ha="center", color=INK, fontsize=7)
    ax.axvline(3.5, color=GREY, lw=0.6, ls=":")
    ax.set_xticks(x)
    ax.set_xticklabels(GROUPS, fontsize=7)
    ax.set_ylabel("Share of pairs linked")
    ax.set_ylim(0, 1.12)
    ax.legend(frameon=False, fontsize=7, ncol=2, loc="lower center", bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(pad=0.3)
    fig.savefig(path)


if __name__ == "__main__":
    ablation_figure()
    slices_figure()
