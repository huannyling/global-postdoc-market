"""
Shared figure utilities: palette, fonts, layout helpers.
"""

import matplotlib.pyplot as plt
import matplotlib as mpl

# ── publication-quality rcparams ─────────────────────────────────────────────
RC = {
    "font.family": "sans-serif",
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.labelsize": 9,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 8,
    "figure.dpi": 150,
    "savefig.dpi": 300,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.linewidth": 0.5,
    "lines.linewidth": 1.5,
    "patch.linewidth": 0.5,
}

REGION_PALETTE = {
    "Western Europe":  "#2196F3",
    "Eastern Europe":  "#90CAF9",
    "North America":   "#F44336",
    "East Asia":       "#FF9800",
    "South Asia":      "#FFCC02",
    "Middle East":     "#9C27B0",
    "Oceania":         "#4CAF50",
    "Latin America":   "#009688",
    "Africa":          "#795548",
}

DISCIPLINE_PALETTE = {
    "life sciences":                   "#E91E63",
    "health / medicine":               "#F44336",
    "ecology / environment / climate": "#4CAF50",
    "computer science / AI":           "#2196F3",
    "physical sciences":               "#9C27B0",
    "engineering":                     "#FF9800",
    "social sciences":                 "#009688",
    "economics":                       "#795548",
    "interdisciplinary":               "#607D8B",
}

REGION_ORDER = [
    "Western Europe", "North America", "East Asia", "Oceania",
    "Eastern Europe", "Latin America", "Middle East", "South Asia", "Africa",
]

DISCIPLINE_ORDER = [
    "life sciences", "health / medicine", "ecology / environment / climate",
    "computer science / AI", "physical sciences", "engineering",
    "social sciences", "economics", "interdisciplinary",
]


def apply_style():
    mpl.rcParams.update(RC)


def savefig(fig, path, tight=True):
    if tight:
        fig.tight_layout()
    fig.savefig(path, bbox_inches="tight")
    plt.close(fig)


def panel_label(ax, label, x=-0.12, y=1.05, fontsize=12, fontweight="bold"):
    ax.text(x, y, label, transform=ax.transAxes,
            fontsize=fontsize, fontweight=fontweight, va="top", ha="left")


def region_colors(regions):
    return [REGION_PALETTE.get(r, "#BDBDBD") for r in regions]


def discipline_colors(disciplines):
    return [DISCIPLINE_PALETTE.get(d, "#BDBDBD") for d in disciplines]
