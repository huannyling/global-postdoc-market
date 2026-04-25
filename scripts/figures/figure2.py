"""
Figure 2: What job ads reveal beyond salary
Panels:
  A. Median salary vs cost-of-living by country (scatter)
  B. Cost-of-living-adjusted salary by region (violin / box)
  C. Visa / relocation / benefits by region (horizontal grouped bar)
  D. Skills demand heatmap by discipline
  E. Research theme (discipline) distribution across regions and years
"""

import os
import logging
import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.ticker as mticker
from matplotlib.colors import Normalize
from matplotlib.cm import ScalarMappable

from .fig_utils import (
    apply_style, savefig, panel_label,
    REGION_PALETTE, DISCIPLINE_PALETTE, REGION_ORDER, DISCIPLINE_ORDER,
)

logger = logging.getLogger(__name__)
warnings.filterwarnings("ignore")


def panel_A_salary_vs_col(ax, sal_col_df):
    """Scatter: median salary vs COL by country, colored by region."""
    df = sal_col_df.dropna(subset=["median_salary_usd", "mean_col"]).copy()
    if df.empty:
        ax.text(0.5, 0.5, "No data", ha="center", va="center"); return

    for region in REGION_ORDER:
        sub = df[df["region"] == region]
        if sub.empty:
            continue
        color = REGION_PALETTE.get(region, "#BDBDBD")
        ax.scatter(sub["mean_col"], sub["median_salary_usd"] / 1000,
                   s=sub["n"].clip(5, 500) / 5 + 20,
                   c=color, label=region, alpha=0.75, edgecolors="white",
                   linewidths=0.4, zorder=3)
        # annotate top countries
        for _, row in sub.nlargest(2, "n").iterrows():
            ax.annotate(
                row["country"][:12], (row["mean_col"], row["median_salary_usd"] / 1000),
                fontsize=6, color="#333333", xytext=(3, 3), textcoords="offset points"
            )

    ax.set_xlabel("Cost-of-Living Index (NYC = 100)", fontsize=8)
    ax.set_ylabel("Median annual salary (USD '000)", fontsize=8)
    ax.set_title("A. Salary vs. cost-of-living by country", fontsize=9, pad=4)
    ax.legend(fontsize=6, ncol=2, loc="upper left", framealpha=0.7)

    # reference line: salary proportional to COL
    col_range = np.linspace(df["mean_col"].min(), df["mean_col"].max(), 100)
    ref_salary = col_range * 0.55  # rough proportionality line
    ax.plot(col_range, ref_salary, "--", color="#BDBDBD", linewidth=0.8,
            label="proportional reference", alpha=0.6)


def panel_B_adjusted_salary(ax, df):
    """Box plot: COL-adjusted salary by region."""
    region_order = [r for r in REGION_ORDER if r in df["region"].unique()]
    data = []
    for region in region_order:
        vals = df.loc[df["region"] == region, "adjusted_salary_usd"].dropna()
        data.append(vals.values / 1000)

    bp = ax.boxplot(
        data, vert=True, patch_artist=True, notch=False,
        medianprops={"color": "white", "linewidth": 1.5},
        whiskerprops={"linewidth": 0.8},
        flierprops={"marker": "o", "markersize": 2, "alpha": 0.4},
    )
    for patch, region in zip(bp["boxes"], region_order):
        patch.set_facecolor(REGION_PALETTE.get(region, "#BDBDBD"))
        patch.set_alpha(0.8)

    ax.set_xticks(range(1, len(region_order) + 1))
    ax.set_xticklabels(region_order, rotation=40, ha="right", fontsize=7)
    ax.set_ylabel("COL-adjusted salary (USD '000)", fontsize=8)
    ax.set_title("B. COL-adjusted salary by region", fontsize=9, pad=4)
    ax.yaxis.set_major_formatter(mticker.FuncFormatter(lambda x, _: f"{x:.0f}k"))


def panel_C_support_rates(ax, visa_df):
    """Horizontal grouped bar: visa/relocation/benefits by region."""
    region_order = [r for r in REGION_ORDER if r in visa_df["region"].values]
    sub = visa_df.set_index("region").reindex(region_order)

    metrics = ["visa_support_mentioned", "relocation_support_mentioned",
               "health_insurance_mentioned", "parental_leave_mentioned"]
    labels = ["Visa support", "Relocation support", "Health insurance", "Parental leave"]
    colors = ["#1565C0", "#43A047", "#E53935", "#FF9800"]

    x = np.arange(len(region_order))
    width = 0.2
    for i, (col, label, color) in enumerate(zip(metrics, labels, colors)):
        if col not in sub.columns:
            continue
        vals = sub[col].fillna(0).values
        ax.barh(x + (i - 1.5) * width, vals, height=width,
                color=color, label=label, alpha=0.85, edgecolor="white")

    ax.set_yticks(x)
    ax.set_yticklabels(region_order, fontsize=8)
    ax.set_xlabel("% of job ads", fontsize=8)
    ax.set_title("C. Support and benefit mention rates by region", fontsize=9, pad=4)
    ax.legend(fontsize=7, loc="lower right")
    ax.set_xlim(0, 110)


def panel_D_skills_heatmap(ax, skills_disc_df):
    """Heatmap: skill demand by discipline."""
    skill_cols = [c for c in skills_disc_df.columns if c != "discipline"]
    # shorten skill names
    short_names = {
        "python": "Python", "r": "R", "matlab": "MATLAB", "linux": "Linux",
        "statistics": "Stats", "machine_learning": "ML", "ai": "AI",
        "bioinformatics": "Bioinfo", "sequencing": "Sequencing",
        "gis": "GIS", "remote_sensing": "RS", "fieldwork": "Field",
        "wet_lab": "Wet Lab", "microscopy": "Micro", "modeling": "Modelling",
        "data_analysis": "DataAnal",
    }
    disc_order = [d for d in DISCIPLINE_ORDER if d in skills_disc_df["discipline"].values]
    sub = skills_disc_df.set_index("discipline").reindex(disc_order)[skill_cols]
    sub.columns = [short_names.get(c, c) for c in sub.columns]

    mat = sub.values.astype(float)
    im = ax.imshow(mat, cmap="YlOrRd", aspect="auto", vmin=0, vmax=100)

    ax.set_xticks(range(len(sub.columns)))
    ax.set_xticklabels(sub.columns, rotation=45, ha="right", fontsize=7)
    ax.set_yticks(range(len(disc_order)))
    ax.set_yticklabels(disc_order, fontsize=7)

    # value annotations — only annotate cells wide enough to show text
    n_cols = mat.shape[1]
    annotate = n_cols <= 18  # skip annotation on very wide heatmaps
    if annotate:
        for i in range(mat.shape[0]):
            for j in range(mat.shape[1]):
                v = mat[i, j]
                if not np.isnan(v):
                    ax.text(j, i, f"{v:.0f}", ha="center", va="center",
                            fontsize=5, color="black" if v < 60 else "white")

    plt.colorbar(im, ax=ax, shrink=0.8, label="% mentioning skill", pad=0.01)
    ax.set_title("D. Skills demand heatmap by discipline (%)", fontsize=9, pad=4)


def panel_E_theme_trends(ax, df):
    """Stacked area or line: discipline trend by year 2020–2025."""
    disc_order = [d for d in DISCIPLINE_ORDER if d in df["discipline"].unique()]
    years = sorted(df["year"].dropna().unique())
    years = [y for y in years if 2020 <= y <= 2025]
    if not years:
        ax.text(0.5, 0.5, "No data", ha="center", va="center"); return

    matrix = []
    for year in years:
        sub = df[df["year"] == year]
        counts = sub["discipline"].value_counts()
        total = len(sub)
        row = [counts.get(d, 0) / total * 100 for d in disc_order]
        matrix.append(row)

    mat = np.array(matrix).T  # (n_disc, n_years)
    bottom = np.zeros(len(years))
    for i, disc in enumerate(disc_order):
        ax.fill_between(years, bottom, bottom + mat[i], alpha=0.85,
                        color=DISCIPLINE_PALETTE.get(disc, "#BDBDBD"), label=disc)
        bottom = bottom + mat[i]

    ax.set_xlim(min(years), max(years))
    ax.set_ylim(0, 100)
    ax.set_xlabel("Year", fontsize=8)
    ax.set_ylabel("% of ads", fontsize=8)
    ax.set_title("E. Discipline mix trend 2020–2025", fontsize=9, pad=4)
    ax.set_xticks(years)
    ax.set_xticklabels([str(int(y)) for y in years], fontsize=8)
    ax.legend(fontsize=5.5, loc="center left", bbox_to_anchor=(1.01, 0.5),
              ncol=1, framealpha=0.7)


def make_figure2(df, sal_col_df, visa_df, skills_disc_df, output_dir):
    """Compose Figure 2 and save."""
    apply_style()
    fig = plt.figure(figsize=(18, 14))
    gs = gridspec.GridSpec(3, 3, figure=fig, hspace=0.50, wspace=0.45,
                           height_ratios=[1, 1, 1])

    ax_A = fig.add_subplot(gs[0, :2])
    ax_B = fig.add_subplot(gs[0, 2])
    ax_C = fig.add_subplot(gs[1, :2])
    ax_D = fig.add_subplot(gs[1:, 2])
    ax_E = fig.add_subplot(gs[2, :2])

    panel_A_salary_vs_col(ax_A, sal_col_df)
    panel_B_adjusted_salary(ax_B, df)
    panel_C_support_rates(ax_C, visa_df)
    panel_D_skills_heatmap(ax_D, skills_disc_df)
    panel_E_theme_trends(ax_E, df)

    fig.suptitle(
        "Figure 2. Postdoctoral Employment Conditions and Skills Demand (2020–2025)",
        fontsize=13, fontweight="bold", y=1.01
    )

    os.makedirs(output_dir, exist_ok=True)
    out_path = f"{output_dir}/figure2_conditions_skills.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    logger.info(f"[figure2] saved → {out_path}")

    _save_individual_panels(df, sal_col_df, visa_df, skills_disc_df, output_dir)
    return out_path


def _save_individual_panels(df, sal_col_df, visa_df, skills_disc_df, output_dir):
    apply_style()

    specs = [
        ("fig2A_salary_vs_col", (8, 5), lambda ax: panel_A_salary_vs_col(ax, sal_col_df)),
        ("fig2B_adjusted_salary", (7, 5), lambda ax: panel_B_adjusted_salary(ax, df)),
        ("fig2C_support_rates", (9, 5), lambda ax: panel_C_support_rates(ax, visa_df)),
        ("fig2E_theme_trends", (9, 5), lambda ax: panel_E_theme_trends(ax, df)),
    ]
    for name, size, fn in specs:
        fig, ax = plt.subplots(figsize=size)
        fn(ax)
        fig.tight_layout()
        fig.savefig(f"{output_dir}/{name}.png", dpi=300, bbox_inches="tight")
        plt.close(fig)

    # heatmap needs extra height
    fig, ax = plt.subplots(figsize=(10, 7))
    panel_D_skills_heatmap(ax, skills_disc_df)
    fig.tight_layout()
    fig.savefig(f"{output_dir}/fig2D_skills_heatmap.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
