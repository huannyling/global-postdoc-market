"""
Figure 2 — Policy-refined version
===================================
Five panels, rebalanced for a Science Policy Forum publication.

Layout (3-row × 3-col grid, height_ratios=[1.1, 1.05, 0.72]):
  A  [row 0, cols 0-1]  Salary vs. COL scatter
  B  [row 0, col  2  ]  COL-adjusted salary box plot
  C  [row 1, cols 0-1]  Support / benefit mention rates (horizontal bars)
  D  [row 1-2, col 2 ]  Skills demand heatmap  (spans both lower rows)
  E  [row 2, cols 0-1]  Discipline mix 2020-2025 (compact; legend below axes)

Outputs:
  figures/figure2_policy_refined.png  (300 dpi composite)
  figures/figure2_policy_refined.pdf
  figures/fig2p_{A-E}_*.png           (individual panels)
"""

import os
import logging
import warnings
import textwrap

import numpy as np
import pandas as pd
import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.ticker as mticker
import matplotlib.patches as mpatches
from matplotlib.colors import LinearSegmentedColormap

from .fig_utils import (
    apply_style, REGION_PALETTE, DISCIPLINE_PALETTE,
    REGION_ORDER, DISCIPLINE_ORDER,
)

logger = logging.getLogger(__name__)
warnings.filterwarnings("ignore")

# ── shared style constants ────────────────────────────────────────────────────
TITLE_FS  = 8.5    # panel title font size
LABEL_FS  = 7.5    # axis label font size
TICK_FS   = 7.0    # tick label font size
ANNOT_FS  = 6.0    # in-plot annotation font size
LEG_FS    = 6.5    # legend font size

PANEL_LETTERS = {
    "A": (-0.09, 1.04), "B": (-0.14, 1.04),
    "C": (-0.09, 1.04), "D": (-0.14, 1.04),
    "E": (-0.09, 1.04),
}

def _letter(ax, letter):
    x, y = PANEL_LETTERS.get(letter, (-0.09, 1.04))
    ax.text(x, y, letter, transform=ax.transAxes,
            fontsize=11, fontweight="bold", va="top", ha="left")


# ── Panel A ───────────────────────────────────────────────────────────────────
def panel_A(ax, sal_col_df):
    """Salary vs. cost-of-living scatter, country-level."""
    df = sal_col_df.dropna(subset=["median_salary_usd", "mean_col"]).copy()
    if df.empty:
        ax.text(0.5, 0.5, "No data", ha="center", va="center"); return

    # reference proportionality line first (behind dots)
    col_range = np.linspace(15, 125, 200)
    ax.plot(col_range, col_range * 0.52, "--", color="#CCCCCC",
            linewidth=1.0, zorder=1, label="Proportional ref.")

    for region in REGION_ORDER:
        sub = df[df["region"] == region]
        if sub.empty:
            continue
        color = REGION_PALETTE.get(region, "#BDBDBD")
        sizes = (sub["n"].clip(5, 300) / 5 + 15).values
        ax.scatter(sub["mean_col"], sub["median_salary_usd"] / 1000,
                   s=sizes, c=color, label=region,
                   alpha=0.80, edgecolors="white", linewidths=0.35, zorder=3)
        # annotate top-2 countries by n
        for _, row in sub.nlargest(2, "n").iterrows():
            name = row["country"]
            # shorten long names
            name = {"United States": "USA", "United Kingdom": "UK",
                    "Australia": "Aus.", "Canada": "Can.",
                    "New Zealand": "NZ", "Switzerland": "CHE",
                    "Singapore": "SGP", "Germany": "DEU",
                    "Netherlands": "NLD", "France": "FRA"}.get(name, name[:8])
            ax.annotate(name,
                        xy=(row["mean_col"], row["median_salary_usd"] / 1000),
                        xytext=(3, 3), textcoords="offset points",
                        fontsize=ANNOT_FS, color="#444444", zorder=5)

    ax.set_xlabel("Cost-of-Living Index (NYC = 100)", fontsize=LABEL_FS)
    ax.set_ylabel("Median salary (USD '000 / yr)", fontsize=LABEL_FS)
    ax.tick_params(labelsize=TICK_FS)
    ax.set_title("Salary vs. purchasing power", fontsize=TITLE_FS, pad=3)

    # compact two-column legend (region colours only; no reference line in legend)
    handles = [mpatches.Patch(color=REGION_PALETTE.get(r, "#BDBDBD"), label=r)
               for r in REGION_ORDER if r in df["region"].values]
    ax.legend(handles=handles, fontsize=LEG_FS - 0.5, ncol=2,
              loc="upper left", framealpha=0.75, edgecolor="#CCCCCC",
              handlelength=1.0, handleheight=0.8, borderpad=0.5)
    _letter(ax, "A")


# ── Panel B ───────────────────────────────────────────────────────────────────
def panel_B(ax, df):
    """COL-adjusted salary box plot by region."""
    region_order = [r for r in REGION_ORDER if r in df["region"].unique()]

    data = []
    for region in region_order:
        vals = df.loc[df["region"] == region, "adjusted_salary_usd"].dropna()
        data.append(vals.values / 1000)

    bp = ax.boxplot(
        data, vert=True, patch_artist=True, notch=False,
        widths=0.55,
        medianprops={"color": "white", "linewidth": 1.8},
        whiskerprops={"linewidth": 0.7, "color": "#888888"},
        capprops={"linewidth": 0.7, "color": "#888888"},
        flierprops={"marker": "o", "markersize": 2, "alpha": 0.35,
                    "markeredgewidth": 0},
    )
    for patch, region in zip(bp["boxes"], region_order):
        patch.set_facecolor(REGION_PALETTE.get(region, "#BDBDBD"))
        patch.set_alpha(0.85)
        patch.set_linewidth(0.4)

    # short region labels
    short = {
        "Western Europe": "W. Eur.", "Eastern Europe": "E. Eur.",
        "North America": "N. Am.", "East Asia": "E. Asia",
        "South Asia": "S. Asia", "Middle East": "Mid. East",
        "Oceania": "Oceania", "Latin America": "Lat. Am.",
        "Africa": "Africa",
    }
    ax.set_xticks(range(1, len(region_order) + 1))
    ax.set_xticklabels([short.get(r, r) for r in region_order],
                       rotation=42, ha="right", fontsize=TICK_FS - 0.5)
    ax.set_ylabel("COL-adj. salary (USD '000 / yr)", fontsize=LABEL_FS)
    ax.yaxis.set_major_formatter(
        mticker.FuncFormatter(lambda x, _: f"{x:.0f}k"))
    ax.tick_params(axis="y", labelsize=TICK_FS)
    ax.set_title("Purchasing-power-adjusted salary", fontsize=TITLE_FS, pad=3)
    _letter(ax, "B")


# ── Panel C ───────────────────────────────────────────────────────────────────
def panel_C(ax, visa_df):
    """Horizontal grouped bars: support/benefit mention rates."""
    region_order = [r for r in REGION_ORDER if r in visa_df["region"].values]
    sub = visa_df.set_index("region").reindex(region_order)

    metrics = ["visa_support_mentioned", "relocation_support_mentioned",
               "health_insurance_mentioned", "parental_leave_mentioned"]
    labels  = ["Visa support", "Relocation", "Health insurance", "Parental leave"]
    colors  = ["#1565C0", "#43A047", "#E53935", "#FF9800"]

    x     = np.arange(len(region_order))
    width = 0.19
    offsets = np.array([-1.5, -0.5, 0.5, 1.5]) * width

    for (col, label, color, offset) in zip(metrics, labels, colors, offsets):
        if col not in sub.columns:
            continue
        vals = sub[col].fillna(0).values
        ax.barh(x + offset, vals, height=width, color=color,
                label=label, alpha=0.88, edgecolor="white", linewidth=0.3)

    ax.set_yticks(x)
    ax.set_yticklabels(region_order, fontsize=TICK_FS)
    ax.set_xlabel("% of job advertisements", fontsize=LABEL_FS)
    ax.set_xlim(0, 108)
    ax.tick_params(axis="x", labelsize=TICK_FS)
    ax.set_title("Employment condition disclosure by region", fontsize=TITLE_FS, pad=3)
    ax.legend(fontsize=LEG_FS, loc="lower right",
              framealpha=0.80, edgecolor="#CCCCCC",
              handlelength=1.0, ncol=2)
    _letter(ax, "C")


# ── Panel D ───────────────────────────────────────────────────────────────────
def panel_D(ax, skills_disc_df):
    """Skills demand heatmap by discipline (compact labels).
    Rows that are all-zero (uninformative) are dropped automatically.
    """
    skill_cols = [c for c in skills_disc_df.columns if c != "discipline"]
    short = {
        "python": "Python", "r": "R", "matlab": "MATLAB", "linux": "Linux",
        "statistics": "Stats", "machine_learning": "ML", "ai": "AI",
        "bioinformatics": "Bioinfo", "sequencing": "Seq.",
        "gis": "GIS", "remote_sensing": "RS", "fieldwork": "Field",
        "wet_lab": "Wet lab", "microscopy": "Micro",
        "modeling": "Model.", "data_analysis": "Data",
    }
    disc_short = {
        "life sciences": "Life sci.", "health / medicine": "Medicine",
        "ecology / environment / climate": "Ecology/Env.",
        "computer science / AI": "CS / AI",
        "physical sciences": "Physics/Chem.",
        "engineering": "Engineering",
        "social sciences": "Social sci.",
        "economics": "Economics",
        "interdisciplinary": "Interdiscip.",
    }
    disc_order = [d for d in DISCIPLINE_ORDER if d in skills_disc_df["discipline"].values]
    sub = skills_disc_df.set_index("discipline").reindex(disc_order)[skill_cols].copy()
    sub.columns = [short.get(c, c) for c in sub.columns]

    # drop rows that are all-zero (no skill signal — usually interdisciplinary artifact)
    sub = sub[(sub > 0).any(axis=1)]
    disc_order_filtered = list(sub.index)

    # drop columns that are all-zero across remaining rows
    sub = sub.loc[:, (sub > 0).any(axis=0)]

    mat = sub.values.astype(float)
    cmap = LinearSegmentedColormap.from_list("skills", ["#FFF9F0", "#BF360C"])
    im = ax.imshow(mat, cmap=cmap, aspect="auto", vmin=0, vmax=100)

    ax.set_xticks(range(len(sub.columns)))
    ax.set_xticklabels(sub.columns, rotation=50, ha="right", fontsize=TICK_FS - 1)
    ax.set_yticks(range(len(disc_order_filtered)))
    ax.set_yticklabels([disc_short.get(d, d) for d in disc_order_filtered],
                       fontsize=TICK_FS)

    # annotate cells with at least 1% prevalence (suppresses floating-point near-zero noise)
    for i in range(mat.shape[0]):
        for j in range(mat.shape[1]):
            v = mat[i, j]
            if v >= 1:
                ax.text(j, i, f"{v:.0f}",
                        ha="center", va="center", fontsize=4.8,
                        color="white" if v >= 65 else "#333333")

    cb = plt.colorbar(im, ax=ax, shrink=0.75, pad=0.02, aspect=18)
    cb.set_label("% mentioning skill", fontsize=ANNOT_FS + 0.5)
    cb.ax.tick_params(labelsize=ANNOT_FS)
    ax.set_title("Skills demand by discipline", fontsize=TITLE_FS, pad=3)
    _letter(ax, "D")


# ── Panel E ───────────────────────────────────────────────────────────────────
def panel_E(ax, df, legend_ax=None):
    """Compact stacked-area discipline mix 2020–2025.

    Legend is placed below the axes (outside) via bbox_to_anchor.
    Pass legend_ax to draw the legend on a separate invisible axes.
    """
    disc_order = [d for d in DISCIPLINE_ORDER if d in df["discipline"].unique()]
    years = sorted(y for y in df["year"].dropna().unique() if 2020 <= y <= 2025)
    if not years:
        ax.text(0.5, 0.5, "No data", ha="center", va="center"); return

    matrix = []
    for year in years:
        sub = df[df["year"] == year]
        counts = sub["discipline"].value_counts()
        total  = len(sub)
        matrix.append([counts.get(d, 0) / total * 100 for d in disc_order])

    mat    = np.array(matrix).T          # (n_disc, n_years)
    bottom = np.zeros(len(years))

    patch_handles = []
    for i, disc in enumerate(disc_order):
        color = DISCIPLINE_PALETTE.get(disc, "#BDBDBD")
        ax.fill_between(years, bottom, bottom + mat[i],
                        alpha=0.88, color=color, linewidth=0)
        patch_handles.append(
            mpatches.Patch(facecolor=color, label=disc, alpha=0.88))
        bottom = bottom + mat[i]

    ax.set_xlim(min(years), max(years))
    ax.set_ylim(0, 100)
    ax.set_xlabel("Year", fontsize=LABEL_FS)
    ax.set_ylabel("Share of ads (%)", fontsize=LABEL_FS)
    ax.set_xticks(years)
    ax.set_xticklabels([str(int(y)) for y in years], fontsize=TICK_FS)
    ax.tick_params(axis="y", labelsize=TICK_FS)
    ax.set_title("Discipline composition 2020–2025", fontsize=TITLE_FS, pad=3)

    # Legend: 3-column row below the panel
    ax.legend(handles=patch_handles,
              fontsize=LEG_FS, ncol=3,
              loc="upper center",
              bbox_to_anchor=(0.5, -0.22),
              framealpha=0.80, edgecolor="#CCCCCC",
              handlelength=1.0, handleheight=0.9,
              borderpad=0.5, columnspacing=0.8)
    _letter(ax, "E")


# ── Composite figure ──────────────────────────────────────────────────────────
def make_figure2_policy(df, sal_col_df, visa_df, skills_disc_df, output_dir):
    """
    Build the policy-refined Figure 2 composite.
    Height ratios: [1.1, 1.05, 0.72] — Panel E is shorter than A and C.
    """
    apply_style()
    mpl.rcParams.update({
        "axes.spines.top":   False,
        "axes.spines.right": False,
        "axes.grid":         True,
        "grid.alpha":        0.25,
        "grid.linewidth":    0.4,
    })

    fig = plt.figure(figsize=(16, 13))

    # outer grid: 3 rows × 3 cols
    gs = gridspec.GridSpec(
        3, 3,
        figure=fig,
        hspace=0.58,          # vertical gap between rows
        wspace=0.44,          # horizontal gap between cols
        height_ratios=[1.1, 1.05, 0.72],   # E is shorter
        width_ratios=[1.05, 1.05, 0.90],   # D slightly narrower
    )

    ax_A = fig.add_subplot(gs[0, :2])   # row 0, cols 0-1
    ax_B = fig.add_subplot(gs[0,  2])   # row 0, col 2
    ax_C = fig.add_subplot(gs[1, :2])   # row 1, cols 0-1
    ax_D = fig.add_subplot(gs[1:,  2])  # rows 1-2, col 2  (tall heatmap)
    ax_E = fig.add_subplot(gs[2, :2])   # row 2, cols 0-1  (compact)

    panel_A(ax_A, sal_col_df)
    panel_B(ax_B, df)
    panel_C(ax_C, visa_df)
    panel_D(ax_D, skills_disc_df)
    panel_E(ax_E, df)

    fig.suptitle(
        "Figure 2.  Employment Conditions, Salary, and Skills in the Global Postdoctoral Market",
        fontsize=11, fontweight="bold", y=1.015,
    )

    os.makedirs(output_dir, exist_ok=True)

    png_path = f"{output_dir}/figure2_policy_refined.png"
    pdf_path = f"{output_dir}/figure2_policy_refined.pdf"

    fig.savefig(png_path, dpi=300, bbox_inches="tight")
    fig.savefig(pdf_path,           bbox_inches="tight")
    plt.close(fig)

    logger.info(f"[figure2_policy] PNG → {png_path}")
    logger.info(f"[figure2_policy] PDF → {pdf_path}")

    _save_panels(df, sal_col_df, visa_df, skills_disc_df, output_dir)
    return png_path, pdf_path


# ── individual panel exports ──────────────────────────────────────────────────
def _save_panels(df, sal_col_df, visa_df, skills_disc_df, output_dir):
    apply_style()

    def _save(name, size, fn):
        fig, ax = plt.subplots(figsize=size)
        fn(ax)
        fig.savefig(f"{output_dir}/{name}.png", dpi=300, bbox_inches="tight")
        plt.close(fig)

    _save("fig2p_A_salary_vs_col",    (7, 4.5),  lambda ax: panel_A(ax, sal_col_df))
    _save("fig2p_B_adj_salary",       (6, 4.5),  lambda ax: panel_B(ax, df))
    _save("fig2p_C_support_rates",    (8, 4.5),  lambda ax: panel_C(ax, visa_df))
    _save("fig2p_E_discipline_trend", (8, 4.0),  lambda ax: panel_E(ax, df))

    # heatmap needs more height
    fig, ax = plt.subplots(figsize=(7, 6.5))
    panel_D(ax, skills_disc_df)
    fig.savefig(f"{output_dir}/fig2p_D_skills_heatmap.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    logger.info(f"[figure2_policy] individual panels saved → {output_dir}")
