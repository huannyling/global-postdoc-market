"""
Figure 1: Global structure of the postdoctoral market
Panels:
  A. World map of postdoc posting counts by country
  B. Posting volume by broad region (bar)
  C. Discipline composition by region (100% stacked bar)
  D. Transparency metrics by region (grouped bar)
  E. Annual trend in total postings and salary transparency, 2020–2025
"""

import os
import logging
import warnings
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import matplotlib.gridspec as gridspec
from matplotlib.colors import LinearSegmentedColormap

from .fig_utils import (
    apply_style, savefig, panel_label,
    REGION_PALETTE, DISCIPLINE_PALETTE, REGION_ORDER, DISCIPLINE_ORDER,
)

logger = logging.getLogger(__name__)
warnings.filterwarnings("ignore")


def panel_A_world_map(ax, geo_df):
    """World choropleth map colored by log(n_ads)."""
    import geopandas as gpd
    import os

    # Try cached local file first, then fall back to bubble plot
    world_path = os.path.join(
        os.path.dirname(__file__), "../../data_raw/world_countries.geojson"
    )
    world_path = os.path.normpath(world_path)

    try:
        world = gpd.read_file(world_path)
    except Exception:
        _panel_A_fallback(ax, geo_df)
        return

    # merge — NAME_LONG is the full English country name
    country_counts = geo_df.groupby("country")["n_ads"].sum().reset_index()
    country_counts.columns = ["match_name", "n_ads"]

    # name harmonisation: our names → GeoJSON NAME_LONG
    name_patches = {
        "United States": "United States",
        "South Korea": "South Korea",
        "Czech Republic": "Czechia",
        "UAE": "United Arab Emirates",
        "United Kingdom": "United Kingdom",
        "Russia": "Russia",
        "Taiwan": "Taiwan",
        "Hong Kong": "Hong Kong S.A.R.",
        "Iran": "Iran",
    }
    country_counts["match_name"] = country_counts["match_name"].replace(name_patches)

    # build a name-lookup from multiple columns
    world["_key"] = world["NAME_LONG"].where(
        world["NAME_LONG"].notna(), world["NAME"]
    )
    merged = world.merge(country_counts, left_on="_key", right_on="match_name", how="left")
    merged["log_n"] = np.log1p(merged["n_ads"].fillna(0))

    cmap = LinearSegmentedColormap.from_list("postdoc", ["#F0F4FF", "#0D47A1"])
    merged.plot(
        column="log_n", ax=ax, cmap=cmap,
        linewidth=0.15, edgecolor="#CCCCCC",
        missing_kwds={"color": "#EEEEEE", "edgecolor": "#CCCCCC"},
        legend=False,
        vmin=0,
    )
    ax.set_xlim(-180, 180)
    ax.set_ylim(-60, 85)
    ax.set_axis_off()

    # colorbar
    vmax = merged["log_n"].max()
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=plt.Normalize(vmin=0, vmax=vmax))
    sm.set_array([])
    cbar = plt.colorbar(sm, ax=ax, orientation="horizontal", pad=0.02,
                        fraction=0.025, shrink=0.45, aspect=30)
    # nice tick labels: convert log back to approximate counts
    tick_vals = [0, 1, 2, 3, 4, 5]
    tick_vals = [v for v in tick_vals if v <= vmax]
    cbar.set_ticks(tick_vals)
    cbar.set_ticklabels([f"{int(np.expm1(v))}" for v in tick_vals])
    cbar.set_label("Number of ads (approx.)", fontsize=7)
    cbar.ax.tick_params(labelsize=6)
    ax.set_title("A. Global distribution of postdoc ads by country", fontsize=9, pad=4)


def _panel_A_fallback(ax, geo_df):
    """Fallback: dot-based country plot if geopandas world not available."""
    # approximate centroids
    CENTROIDS = {
        "United States": (-100, 38), "Canada": (-95, 60), "Germany": (10, 51),
        "United Kingdom": (-2, 54), "France": (2, 46), "Netherlands": (5, 52),
        "Switzerland": (8, 47), "Sweden": (18, 63), "China": (105, 35),
        "Japan": (138, 36), "South Korea": (128, 36), "Australia": (133, -27),
        "Singapore": (104, 1), "Brazil": (-52, -10), "India": (78, 21),
        "South Africa": (25, -29), "Argentina": (-64, -34), "Israel": (35, 31),
        "Italy": (12, 42), "Spain": (-3, 40), "Belgium": (4, 50),
        "Denmark": (10, 56), "Norway": (8, 60), "Austria": (14, 47),
        "Poland": (19, 52), "New Zealand": (172, -42), "Mexico": (-102, 23),
        "Saudi Arabia": (45, 24), "Chile": (-71, -30), "Nigeria": (8, 10),
        "Kenya": (37, -1), "Egypt": (30, 27), "Turkey": (35, 39),
        "Portugal": (-8, 39), "Finland": (26, 62), "Czech Republic": (15, 50),
        "Hungary": (19, 47), "UAE": (54, 24), "Taiwan": (121, 24),
        "Hong Kong": (114, 22),
    }
    country_counts = geo_df.groupby("country")["n_ads"].sum()
    xs, ys, sizes, colors = [], [], [], []
    for country, n in country_counts.items():
        if country in CENTROIDS:
            x, y = CENTROIDS[country]
            xs.append(x); ys.append(y)
            sizes.append(max(10, min(800, n / 3)))
            colors.append("#1565C0")

    ax.scatter(xs, ys, s=sizes, c=colors, alpha=0.6, edgecolors="white", linewidths=0.3)
    ax.set_xlim(-180, 180); ax.set_ylim(-60, 85)
    ax.set_facecolor("#E8F0FE")
    ax.set_title("A. Global distribution of postdoc ads (bubble size = n)", fontsize=9, pad=4)
    ax.axis("off")


def panel_B_region_bar(ax, df):
    """Horizontal bar: posting volume by region."""
    region_counts = (
        df.groupby("region")["title"].count()
        .reindex([r for r in REGION_ORDER if r in df["region"].values])
        .dropna()
        .sort_values()
    )
    colors = [REGION_PALETTE.get(r, "#BDBDBD") for r in region_counts.index]
    bars = ax.barh(range(len(region_counts)), region_counts.values, color=colors,
                   edgecolor="white", linewidth=0.5)
    ax.set_yticks(range(len(region_counts)))
    ax.set_yticklabels(region_counts.index, fontsize=8)
    ax.set_xlabel("Number of job ads", fontsize=8)
    ax.set_title("B. Postings by region", fontsize=9, pad=4)

    # direct labels
    for i, v in enumerate(region_counts.values):
        ax.text(v + region_counts.max() * 0.01, i, f"{v:,}", va="center", fontsize=7)
    ax.set_xlim(0, region_counts.max() * 1.18)


def panel_C_discipline_stacked(ax, df):
    """100% stacked horizontal bars: discipline composition by region."""
    disc_order = [d for d in DISCIPLINE_ORDER if d in df["discipline"].unique()]
    region_order = [r for r in REGION_ORDER if r in df["region"].unique()]

    g = df.groupby(["region", "discipline"]).size().reset_index(name="count")
    pivot = g.pivot(index="region", columns="discipline", values="count").fillna(0)
    pivot = pivot.reindex(index=region_order, columns=disc_order, fill_value=0)
    pivot_pct = pivot.div(pivot.sum(axis=1), axis=0) * 100

    left = np.zeros(len(pivot_pct))
    for disc in disc_order:
        vals = pivot_pct[disc].values if disc in pivot_pct.columns else np.zeros(len(region_order))
        color = DISCIPLINE_PALETTE.get(disc, "#BDBDBD")
        ax.barh(range(len(region_order)), vals, left=left,
                color=color, edgecolor="white", linewidth=0.3, label=disc)
        left += vals

    ax.set_yticks(range(len(region_order)))
    ax.set_yticklabels(region_order, fontsize=8)
    ax.set_xlabel("Percentage (%)", fontsize=8)
    ax.set_xlim(0, 100)
    ax.set_title("C. Discipline composition by region", fontsize=9, pad=4)
    ax.legend(loc="lower right", fontsize=6, ncol=1, framealpha=0.7,
              bbox_to_anchor=(1.0, 0.0))


def panel_D_transparency(ax, trans_df, region_order=None):
    """Grouped bar: transparency metrics by region."""
    if region_order is None:
        region_order = [r for r in REGION_ORDER if r in trans_df["region"].values]

    trans_sub = trans_df[trans_df["region"].isin(region_order)].set_index("region")
    trans_sub = trans_sub.reindex(region_order)

    metrics = {
        "Salary listed": "Salary listed",
        "Benefits mentioned": "Benefits mentioned",
        "Visa support mentioned": "Visa support mentioned",
    }
    bar_colors = ["#1565C0", "#43A047", "#E53935"]
    n = len(region_order)
    x = np.arange(n)
    width = 0.25

    for i, (col, label) in enumerate(metrics.items()):
        if col in trans_sub.columns:
            vals = trans_sub[col].fillna(0).values
            ax.bar(x + (i - 1) * width, vals, width=width,
                   color=bar_colors[i], label=label, alpha=0.85, edgecolor="white")

    ax.set_xticks(x)
    ax.set_xticklabels(region_order, rotation=35, ha="right", fontsize=7)
    ax.set_ylabel("% of ads", fontsize=8)
    ax.set_ylim(0, 110)
    ax.set_title("D. Transparency metrics by region", fontsize=9, pad=4)
    ax.legend(fontsize=7, loc="upper right")


def panel_E_annual_trend(ax, trends_df):
    """Dual-axis line: total postings + salary transparency trend 2020–2025."""
    df = trends_df[trends_df["year"].between(2020, 2025)].copy()
    if df.empty:
        ax.text(0.5, 0.5, "No trend data", ha="center", va="center")
        return

    color_ads = "#1565C0"
    color_sal = "#E53935"

    ax.bar(df["year"], df["n_ads"], color=color_ads, alpha=0.4, label="Total ads (left)")
    ax.set_xlabel("Year", fontsize=8)
    ax.set_ylabel("Number of ads", fontsize=8, color=color_ads)
    ax.tick_params(axis="y", labelcolor=color_ads)

    ax2 = ax.twinx()
    ax2.plot(df["year"], df["pct_salary_listed"], "o-", color=color_sal,
             linewidth=1.8, markersize=4, label="% salary listed (right)")
    ax2.set_ylabel("% salary listed", fontsize=8, color=color_sal)
    ax2.tick_params(axis="y", labelcolor=color_sal)
    ax2.set_ylim(0, 100)

    ax.set_title("E. Annual trend: total postings and salary transparency (2020–2025)", fontsize=9, pad=4)
    ax.set_xticks(df["year"].tolist())
    ax.set_xticklabels([str(y) for y in df["year"].tolist()], fontsize=8)

    # combined legend
    lines1, labels1 = ax.get_legend_handles_labels()
    lines2, labels2 = ax2.get_legend_handles_labels()
    ax.legend(lines1 + lines2, labels1 + labels2, fontsize=7, loc="upper left")


def make_figure1(df, geo_df, trans_df, trends_df, output_dir):
    """Compose Figure 1 and save."""
    apply_style()
    fig = plt.figure(figsize=(18, 14))
    gs = gridspec.GridSpec(3, 3, figure=fig, hspace=0.45, wspace=0.45,
                           height_ratios=[1.2, 1, 1])

    ax_A = fig.add_subplot(gs[0, :])    # world map full width
    ax_B = fig.add_subplot(gs[1, 0])
    ax_C = fig.add_subplot(gs[1, 1:])   # wider
    ax_D = fig.add_subplot(gs[2, :2])
    ax_E = fig.add_subplot(gs[2, 2])

    panel_A_world_map(ax_A, geo_df)
    panel_B_region_bar(ax_B, df)
    panel_C_discipline_stacked(ax_C, df)
    panel_D_transparency(ax_D, trans_df)
    panel_E_annual_trend(ax_E, trends_df)

    fig.suptitle(
        "Figure 1. Global Structure of the Postdoctoral Job Market (2020–2025)",
        fontsize=13, fontweight="bold", y=1.01
    )

    os.makedirs(output_dir, exist_ok=True)
    out_path = f"{output_dir}/figure1_global_structure.png"
    fig.savefig(out_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    logger.info(f"[figure1] saved → {out_path}")

    # also save individual panels
    _save_individual_panels(df, geo_df, trans_df, trends_df, output_dir)
    return out_path


def _save_individual_panels(df, geo_df, trans_df, trends_df, output_dir):
    apply_style()
    panels = {
        "fig1A_world_map": lambda ax: panel_A_world_map(ax, geo_df),
        "fig1B_region_volume": lambda ax: panel_B_region_bar(ax, df),
        "fig1E_annual_trend": lambda ax: panel_E_annual_trend(ax, trends_df),
    }
    for name, fn in panels.items():
        fig, ax = plt.subplots(figsize=(8, 5))
        fn(ax)
        fig.tight_layout()
        fig.savefig(f"{output_dir}/{name}.png", dpi=300, bbox_inches="tight")
        plt.close(fig)

    # stacked discipline bar (taller)
    fig, ax = plt.subplots(figsize=(10, 6))
    panel_C_discipline_stacked(ax, df)
    fig.tight_layout()
    fig.savefig(f"{output_dir}/fig1C_discipline_stacked.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    # transparency grouped bar
    fig, ax = plt.subplots(figsize=(10, 5))
    panel_D_transparency(ax, trans_df)
    fig.tight_layout()
    fig.savefig(f"{output_dir}/fig1D_transparency.png", dpi=300, bbox_inches="tight")
    plt.close(fig)
