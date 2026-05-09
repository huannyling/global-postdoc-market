"""
v2 publication-quality figures — updated after full EURAXESS v2 + THE Unijobs v2 collection.

Key changes vs. figure1/2_postdoc_only_reviewed:
  - Reads from postdoc_jobs_master_real_v2.csv (updated master)
  - Figure 1: world map, region counts, salary transparency (corrected), source composition
  - Figure 2: top countries, time distribution (NEW — valid now that THE Unijobs posting_date
    is 100% populated via og:article:published_time), salary by source, data completeness,
    institution concentration
  - EURAXESS ‡ footnote removed (v2 scraper fetches detail pages → salary now available)

Outputs:
  figures/figure1_v2.png / .pdf
  figures/figure2_v2.png / .pdf
  figures/panels/  — individual panel PNGs
"""
from __future__ import annotations

import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.gridspec as gridspec
import matplotlib.colors as mcolors
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd
import seaborn as sns

ROOT      = Path(__file__).resolve().parents[1]
PROC_DIR  = ROOT / "data_processed"
FIG_DIR   = ROOT / "figures"
PANEL_DIR = FIG_DIR / "panels"
PANEL_DIR.mkdir(exist_ok=True)

# Input files
MASTER_V2  = PROC_DIR / "postdoc_jobs_master_real_v2.csv"
GEO_CSV    = PROC_DIR / "analysis_geography.csv"
SAL_CSV    = PROC_DIR / "analysis_salary_transparency.csv"
TIME_CSV   = PROC_DIR / "analysis_time.csv"

# ── Palettes ──────────────────────────────────────────────────────────────────

REGION_PALETTE = {
    "Europe":        "#4C72B0",
    "North America": "#DD8452",
    "Asia":          "#55A868",
    "Oceania":       "#C44E52",
    "Latin America": "#8172B3",
    "Africa":        "#937860",
    "Middle East":   "#DA8BC3",
    "Unknown":       "#CCCCCC",
}
SOURCE_PALETTE = {
    "linkedin_jobs":             "#0A66C2",
    "jobs_ac_uk":                "#E63946",
    "the_unijobs":               "#F4A261",
    "nature_careers_playwright": "#2A9D8F",
    "euraxess":                  "#6A4C93",
    "science_careers":           "#E9C46A",
    "euro_science_jobs":         "#264653",
}
SOURCE_LABELS = {
    "linkedin_jobs":             "LinkedIn",
    "jobs_ac_uk":                "jobs.ac.uk",
    "the_unijobs":               "THE Unijobs",
    "nature_careers_playwright": "Nature Careers",
    "euraxess":                  "EURAXESS",
    "science_careers":           "Science Careers",
    "euro_science_jobs":         "EuroScience Jobs",
}

REGION_ORDER_KNOWN = [
    "Europe", "North America", "Asia", "Oceania",
    "Latin America", "Africa", "Middle East",
]

plt.rcParams.update({
    "font.family":       "sans-serif",
    "font.size":         10,
    "axes.titlesize":    11,
    "axes.titleweight":  "bold",
    "axes.labelsize":    10,
    "axes.spines.top":   False,
    "axes.spines.right": False,
    "xtick.labelsize":   9,
    "ytick.labelsize":   9,
    "legend.fontsize":   8.5,
    "figure.dpi":        150,
})

_EXCL_INST = {
    "Inside Higher Ed", "Academic Positions", "EuroScience Jobs",
    "jobs.ac.uk", "LinkedIn", "Indeed", "Glassdoor", "ResearchGate",
}


# ── Helpers ───────────────────────────────────────────────────────────────────

def _save(fig: plt.Figure, stem: str) -> None:
    for ext in ("png", "pdf"):
        p = FIG_DIR / f"{stem}.{ext}"
        fig.savefig(p, dpi=300, bbox_inches="tight")
        print(f"  saved → {p}")
    plt.close(fig)


def _save_panel(fig: plt.Figure, stem: str) -> None:
    p = PANEL_DIR / f"{stem}.png"
    fig.savefig(p, dpi=300, bbox_inches="tight")
    print(f"  panel → {p}")
    plt.close(fig)


def _src_label(src: str) -> str:
    return SOURCE_LABELS.get(src, src)


# ── World map ─────────────────────────────────────────────────────────────────

def _draw_world_map(ax_placeholder: plt.Axes, df: pd.DataFrame, n_total: int) -> None:
    try:
        import cartopy.crs as ccrs
        import cartopy.feature as cfeature
        from cartopy.io.shapereader import natural_earth, Reader
    except ImportError:
        ax_placeholder.text(0.5, 0.5, "cartopy not installed — map skipped",
                            ha="center", va="center", transform=ax_placeholder.transAxes)
        return

    _NAME_FIX = {
        "United States":  "United States of America",
        "Hong Kong":      "Hong Kong S.A.R.",
        "Czech Republic": "Czechia",
    }
    country_counts = (
        df[df["country"] != "Unknown"]["country"]
        .value_counts()
        .rename(index=lambda n: _NAME_FIX.get(n, n))
    )
    country_counts = country_counts.groupby(level=0).sum()
    vmax = max(country_counts.max(), 10)

    cmap = plt.cm.YlOrRd
    norm = mcolors.LogNorm(vmin=1, vmax=vmax)

    ax_map = ax_placeholder.figure.add_axes(
        ax_placeholder.get_position(),
        projection=ccrs.Robinson(),
        label="cartopy_map",
    )
    ax_placeholder.set_visible(False)
    ax_map.set_global()
    ax_map.add_feature(cfeature.OCEAN,    facecolor="#D6EAF8", zorder=0)
    ax_map.add_feature(cfeature.LAND,     facecolor="#F0F0F0", zorder=1)
    ax_map.add_feature(cfeature.BORDERS,  linewidth=0.3, edgecolor="#AAAAAA", zorder=3)
    ax_map.add_feature(cfeature.COASTLINE,linewidth=0.4, edgecolor="#888888", zorder=3)

    shp = natural_earth(resolution="110m", category="cultural", name="admin_0_countries")
    for rec in Reader(shp).records():
        name  = rec.attributes.get("NAME", "") or ""
        count = country_counts.get(name, 0)
        color = cmap(norm(count)) if count > 0 else "#E8E8E8"
        ax_map.add_geometries(
            [rec.geometry], ccrs.PlateCarree(),
            facecolor=color, edgecolor="#AAAAAA", linewidth=0.3, zorder=2,
        )

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = plt.colorbar(sm, ax=ax_map, orientation="horizontal",
                        fraction=0.035, pad=0.04, shrink=0.55)
    cbar.set_label("Observed postings (log scale)", fontsize=9)
    cbar.ax.tick_params(labelsize=8)

    ax_map.set_title(
        f"A   Global Distribution of Observed Postdoc-Equivalent Postings  (N = {n_total:,})",
        fontsize=11, fontweight="bold", pad=8,
    )
    ax_map.text(
        0.01, -0.08,
        "Shading reflects observed postings on indexed platforms only; not proportional to actual national postdoc supply.",
        transform=ax_map.transAxes, fontsize=7.5, color="#555", va="top",
    )


# ══════════════════════════════════════════════════════════════════════════════
# FIGURE 1 v2
# ══════════════════════════════════════════════════════════════════════════════

def make_figure1_v2(df_geo: pd.DataFrame, df_sal: pd.DataFrame) -> None:
    """
    Panel A: global world map (from geography dataset, all sources)
    Panel B: region counts (geography dataset)
    Panel C: salary transparency by region (corrected — EURAXESS v2 now has salary)
    Panel D: source composition (geography dataset)
    """
    print("[fig1-v2] building …")

    n_total    = len(df_geo)
    n_postdoc  = (df_geo.get("position_type", pd.Series()) == "postdoc").sum()
    n_fellow   = (df_geo.get("position_type", pd.Series()) == "research_fellow").sum()
    n_unknown  = (df_geo["continent_region"] == "Unknown").sum()

    df_known  = df_geo[df_geo["continent_region"] != "Unknown"].copy()

    region_counts = (
        df_known["continent_region"]
        .value_counts()
        .reindex(REGION_ORDER_KNOWN, fill_value=0)
    )

    # Salary transparency: computed from salary dataset (LinkedIn excluded)
    # Map to regions from geo dataset
    if "salary_numeric_extracted_v2" in df_sal.columns:
        sal_by_region = (
            df_sal[df_sal["continent_region"] != "Unknown"]
            .groupby("continent_region")["salary_numeric_extracted_v2"]
            .apply(lambda x: 100 * x.mean())
            .reindex(REGION_ORDER_KNOWN, fill_value=0)
        )
    else:
        sal_by_region = pd.Series(0.0, index=REGION_ORDER_KNOWN)

    src_cts = df_geo["source"].value_counts().rename(index=SOURCE_LABELS)

    # ── layout ────────────────────────────────────────────────────────────────
    fig = plt.figure(figsize=(18, 14))
    gs  = gridspec.GridSpec(3, 2, figure=fig,
                            hspace=0.52, wspace=0.35,
                            height_ratios=[1.1, 0.95, 0.95])
    ax_map = fig.add_subplot(gs[0, :])
    ax_reg = fig.add_subplot(gs[1, 0])
    ax_sal = fig.add_subplot(gs[1, 1])
    ax_src = fig.add_subplot(gs[2, :])   # source composition spans full width

    # ── Panel A: world map ────────────────────────────────────────────────────
    _draw_world_map(ax_map, df_geo, n_total)

    # ── Panel B: region bar ───────────────────────────────────────────────────
    colors_b = [REGION_PALETTE[r] for r in REGION_ORDER_KNOWN]
    bars_b   = ax_reg.barh(
        REGION_ORDER_KNOWN,
        [region_counts[r] for r in REGION_ORDER_KNOWN],
        color=colors_b, edgecolor="white", linewidth=0.5,
    )
    ax_reg.set_xlabel("Number of observed postings")
    ax_reg.set_title("B   Observed Postings by Region")
    ax_reg.invert_yaxis()
    for bar, r in zip(bars_b, REGION_ORDER_KNOWN):
        v = int(region_counts[r])
        ax_reg.text(v + 12, bar.get_y() + bar.get_height() / 2,
                    f"{v:,}", va="center", fontsize=8.5)
    ax_reg.set_xlim(0, region_counts.max() * 1.20)
    ax_reg.text(
        0.99, -0.13,
        f"Note: {n_unknown:,} records with no country identification excluded from regional panels.",
        transform=ax_reg.transAxes, fontsize=7.5, color="#555", ha="right", va="top",
    )

    # ── Panel C: salary transparency by region (corrected) ────────────────────
    pct_vals = [float(sal_by_region.get(r, 0)) for r in REGION_ORDER_KNOWN]
    bars_c   = ax_sal.barh(
        REGION_ORDER_KNOWN, pct_vals,
        color=colors_b, edgecolor="white", linewidth=0.5,
    )
    x_max_c  = max(pct_vals) * 1.35 if max(pct_vals) > 0 else 10
    ax_sal.set_xlabel("% listings with numeric salary extracted")
    ax_sal.set_title("C   Numeric Salary Transparency by Region\n(LinkedIn excluded; EURAXESS v2 now includes detail-page salary)")
    ax_sal.invert_yaxis()
    ax_sal.set_xlim(0, x_max_c)
    for bar, pct in zip(bars_c, pct_vals):
        ax_sal.text(pct + 0.5, bar.get_y() + bar.get_height() / 2,
                    f"{pct:.0f}%", va="center", fontsize=8.5)
    ax_sal.text(
        0.99, -0.13,
        f"Denominator: non-LinkedIn sources only (n = {len(df_sal):,}). "
        "Metric: parseable numeric salary minimum (e.g. '£38,000').",
        transform=ax_sal.transAxes, fontsize=7.5, color="#555", ha="right", va="top",
    )

    # ── Panel D: source composition (horizontal bar) ───────────────────────────
    src_names  = src_cts.index.tolist()
    src_vals   = src_cts.values.tolist()
    src_colors = [
        SOURCE_PALETTE.get(
            {v: k for k, v in SOURCE_LABELS.items()}.get(n, n), "#999"
        )
        for n in src_names
    ]
    bars_d = ax_src.barh(src_names, src_vals, color=src_colors,
                          edgecolor="white", linewidth=0.5)
    ax_src.invert_yaxis()
    ax_src.set_xlabel("Number of observed postdoc-equivalent postings")
    ax_src.set_title("D   Data Source Composition")
    for bar, v in zip(bars_d, src_vals):
        pct = 100 * v / n_total
        ax_src.text(v + 5, bar.get_y() + bar.get_height() / 2,
                    f"{v:,}  ({pct:.0f}%)", va="center", fontsize=8.5)
    ax_src.set_xlim(0, max(src_vals) * 1.28)

    li_pct = 100 * src_cts.get("LinkedIn", 0) / n_total
    ax_src.text(
        0.99, -0.10,
        f"LinkedIn ({li_pct:.0f}% of records) is included here for completeness "
        "but excluded from salary and full-text analyses (no salary disclosure, no full-text access).",
        transform=ax_src.transAxes, fontsize=7.5, color="#8B0000", ha="right", va="top",
    )

    # ── Suptitle ──────────────────────────────────────────────────────────────
    fig.suptitle(
        "Observed Postdoctoral Job Postings — Global Overview  [v2 dataset]\n"
        f"Postdoc-equivalent positions: N = {n_total:,}  "
        f"(explicitly-titled postdoc: {n_postdoc:,}; research fellow/associate: {n_fellow:,})",
        fontsize=12, fontweight="bold", y=0.995,
    )

    _save(fig, "figure1_v2")
    print("[fig1-v2] done")


# ══════════════════════════════════════════════════════════════════════════════
# FIGURE 2 v2
# ══════════════════════════════════════════════════════════════════════════════

def _make_time_panel(ax: plt.Axes, df_time: pd.DataFrame, n_total: int) -> None:
    """Stacked monthly posting counts by source (uses analysis_time.csv)."""
    if df_time.empty or "posting_year_month" not in df_time.columns:
        ax.text(0.5, 0.5, "No time data available", ha="center", va="center",
                transform=ax.transAxes, fontsize=10)
        ax.set_title("B   Posting Volume Over Time")
        return

    # Pivot: rows = month, cols = source
    pivot = (
        df_time.groupby(["posting_year_month", "source"])
        .size()
        .unstack(fill_value=0)
    )
    # Sort columns by total (largest on top of stack)
    pivot = pivot[pivot.sum().sort_values(ascending=False).index]

    # Keep only months with ≥ 1 posting; sort chronologically
    pivot = pivot[pivot.sum(axis=1) > 0].sort_index()

    # Thin the x-axis for readability: show every 3rd month
    x     = np.arange(len(pivot))
    ticks = x[::3]
    tick_labels = [str(pivot.index[i]) for i in ticks]

    bottom = np.zeros(len(pivot))
    for src in pivot.columns:
        color = SOURCE_PALETTE.get(src, "#999")
        label = SOURCE_LABELS.get(src, src)
        vals  = pivot[src].values.astype(float)
        ax.bar(x, vals, bottom=bottom, color=color, label=label,
               edgecolor="none", width=0.85, alpha=0.88)
        bottom += vals

    ax.set_xticks(ticks)
    ax.set_xticklabels(tick_labels, rotation=45, ha="right", fontsize=8)
    ax.set_ylabel("Postings per month")
    ax.set_title(
        f"B   Posting Volume Over Time  (n = {len(df_time):,} records with valid date)"
    )
    ax.legend(fontsize=7.5, loc="upper left", framealpha=0.85,
              ncol=2, handlelength=1.0)
    ax.text(
        0.99, -0.18,
        "THE Unijobs posting_date now 100% populated via og:article:published_time (v2 fix). "
        "LinkedIn excluded (posting_date unreliable).",
        transform=ax.transAxes, fontsize=7.5, color="#555", ha="right", va="top",
    )


def make_figure2_v2(df_geo: pd.DataFrame, df_sal: pd.DataFrame,
                    df_time: pd.DataFrame, df_full: pd.DataFrame) -> None:
    """
    Panel A: top 15 countries
    Panel B: posting volume over time (NEW — THE Unijobs date now valid)
    Panel C: salary transparency by source (text vs numeric)
    Panel D: data completeness heatmap
    Panel E: top 20 institutions
    """
    print("[fig2-v2] building …")

    n_total   = len(df_geo)
    df_known  = df_geo[df_geo["continent_region"] != "Unknown"].copy()
    n_unknown = (df_geo["continent_region"] == "Unknown").sum()

    # ── Panel A data: top countries ───────────────────────────────────────────
    top_countries = df_geo[df_geo["country"] != "Unknown"]["country"].value_counts().head(15)
    c_to_reg      = df_geo.drop_duplicates("country").set_index("country")["continent_region"].to_dict()
    c_names, c_vals = top_countries.index.tolist(), top_countries.values.tolist()
    c_colors = [REGION_PALETTE.get(c_to_reg.get(c, "Unknown"), "#999") for c in c_names]

    # ── Panel C data: salary by source ────────────────────────────────────────
    sal_cols  = ["salary_text_listed_v2", "salary_numeric_extracted_v2"]
    sal_cols  = [c for c in sal_cols if c in df_sal.columns]
    if sal_cols:
        sal_src = (
            df_sal.groupby("source")[sal_cols]
            .mean()
            .multiply(100)
            .rename(index=SOURCE_LABELS)
        )
        if "salary_numeric_extracted_v2" in sal_src.columns:
            sal_src = sal_src.sort_values("salary_numeric_extracted_v2", ascending=True)
        src_n_sal = df_sal.groupby("source").size().rename(index=SOURCE_LABELS)
    else:
        sal_src   = pd.DataFrame()
        src_n_sal = pd.Series(dtype=int)

    # ── Panel D data: completeness heatmap ────────────────────────────────────
    comp_fields = {
        "title":                       "Title",
        "institution":                 "Institution",
        "country":                     "Country",
        "salary_text_listed_v2":       "Salary text\ndetected",
        "salary_numeric_extracted_v2": "Numeric salary\nextracted",
        "full_text":                   "Full text",
        "posting_date":                "Posting date",
    }
    comp_data: dict[str, dict[str, float]] = {}
    for src, grp in df_geo.groupby("source"):
        lbl = SOURCE_LABELS.get(src, src)
        comp_data[lbl] = {}
        for f, fl in comp_fields.items():
            if f not in grp.columns:
                comp_data[lbl][fl] = 0.0
                continue
            if f in ("salary_text_listed_v2", "salary_numeric_extracted_v2"):
                comp_data[lbl][fl] = 100 * grp[f].mean()
            elif f == "full_text":
                comp_data[lbl][fl] = 100 * (
                    grp[f].notna()
                    & ~grp[f].astype(str).str.strip().str.lower().isin(["unknown", "nan", "none", ""])
                    & (grp[f].astype(str).str.len() >= 100)
                ).mean()
            elif f == "posting_date":
                parsed = pd.to_datetime(grp[f], errors="coerce")
                comp_data[lbl][fl] = 100 * parsed.notna().mean()
            else:
                comp_data[lbl][fl] = 100 * grp[f].notna().mean()
    comp_df = pd.DataFrame(comp_data).T

    # ── Panel E data: top institutions ────────────────────────────────────────
    top_inst = df_geo[~df_geo["institution"].isin(_EXCL_INST)]["institution"].value_counts().head(20)
    i_to_reg = df_geo.drop_duplicates("institution").set_index("institution")["continent_region"].to_dict()
    i_colors = [REGION_PALETTE.get(i_to_reg.get(n, "Unknown"), "#999") for n in top_inst.index]
    i_labels = [textwrap.shorten(n, 30, placeholder="…") for n in top_inst.index]

    # ── layout ────────────────────────────────────────────────────────────────
    fig, axes = plt.subplots(3, 2, figsize=(17, 18))
    fig.subplots_adjust(hspace=0.62, wspace=0.42)
    (ax_cnt, ax_time), (ax_sal_src, ax_comp), (ax_inst, ax_blank) = axes

    # Hide the blank 6th panel
    ax_blank.set_visible(False)

    # ── Panel A: top countries ────────────────────────────────────────────────
    bars_a = ax_cnt.barh(c_names, c_vals, color=c_colors, edgecolor="white", linewidth=0.5)
    ax_cnt.set_xlabel("Number of observed postings")
    ax_cnt.set_title(f"A   Top 15 Countries  (postdoc-equiv.; N = {n_total:,})")
    ax_cnt.invert_yaxis()
    for bar, v in zip(bars_a, c_vals):
        ax_cnt.text(v + 8, bar.get_y() + bar.get_height() / 2,
                    f"{v:,}", va="center", fontsize=8.5)
    ax_cnt.set_xlim(0, max(c_vals) * 1.22)
    seen_reg: dict[str, str] = {}
    for c, col in zip(c_names, c_colors):
        reg = c_to_reg.get(c, "Unknown")
        if reg not in seen_reg:
            seen_reg[reg] = col
    ax_cnt.legend(
        handles=[mpatches.Patch(color=col, label=reg) for reg, col in seen_reg.items()],
        fontsize=8, loc="lower right", framealpha=0.8,
    )

    # ── Panel B: time distribution ────────────────────────────────────────────
    _make_time_panel(ax_time, df_time, n_total)

    # ── Panel C: salary by source ─────────────────────────────────────────────
    if not sal_src.empty:
        y  = np.arange(len(sal_src))
        w2 = 0.38
        col_text = "salary_text_listed_v2"
        col_num  = "salary_numeric_extracted_v2"
        if col_text in sal_src.columns:
            ax_sal_src.barh(
                y - w2 / 2, sal_src[col_text], w2,
                label="Salary text detected",
                color="#5B9BD5", alpha=0.85, edgecolor="white",
            )
        if col_num in sal_src.columns:
            ax_sal_src.barh(
                y + w2 / 2, sal_src[col_num], w2,
                label="Numeric salary extracted",
                color="#E63946", alpha=0.85, edgecolor="white",
            )
        ax_sal_src.set_yticks(y)
        ax_sal_src.set_yticklabels(sal_src.index, fontsize=9)
        ax_sal_src.set_xlabel("% of source's postdoc-equiv. postings")
        ax_sal_src.set_title(
            "C   Salary Disclosure by Source — Two Metrics\n"
            "(LinkedIn excluded; postdoc-equiv. records only)"
        )
        ax_sal_src.legend(fontsize=8.5, loc="lower right", framealpha=0.9)
        ax_sal_src.set_xlim(0, 115)
        for i, name in enumerate(sal_src.index):
            n_s     = src_n_sal.get(name, 0)
            vals    = [sal_src[c].iloc[i] for c in sal_cols]
            max_val = max(vals) if vals else 0
            ax_sal_src.text(max_val + 1.5, i, f"n = {n_s:,}",
                            va="center", fontsize=7.5, color="#555")
    else:
        ax_sal_src.text(0.5, 0.5, "Salary columns not found in dataset",
                        ha="center", va="center", transform=ax_sal_src.transAxes)
        ax_sal_src.set_title("C   Salary Disclosure by Source")

    # ── Panel D: completeness heatmap ─────────────────────────────────────────
    if not comp_df.empty:
        sns.heatmap(
            comp_df, ax=ax_comp, cmap="RdYlGn", vmin=0, vmax=100,
            annot=True, fmt=".0f",
            cbar_kws={"label": "% complete / detected", "shrink": 0.8},
            linewidths=0.5, linecolor="white",
            annot_kws={"size": 8},
        )
    ax_comp.set_title(
        "D   Data Completeness by Source\n(all postdoc-equiv. records)"
    )
    ax_comp.tick_params(axis="x", rotation=25, labelsize=8)
    ax_comp.tick_params(axis="y", labelsize=8.5)

    # ── Panel E: top institutions ─────────────────────────────────────────────
    ax_inst.barh(i_labels, top_inst.values, color=i_colors, edgecolor="white", linewidth=0.5)
    ax_inst.set_xlabel("Number of observed postings")
    ax_inst.set_title(f"E   Top 20 Institutions  (postdoc-equiv., n = {n_total:,})")
    ax_inst.invert_yaxis()
    ax_inst.tick_params(axis="y", labelsize=7.5)
    for i_idx, v in enumerate(top_inst.values):
        ax_inst.text(v + 0.8, i_idx, f"{v:,}", va="center", fontsize=8)
    ax_inst.set_xlim(0, top_inst.max() * 1.20)
    ax_inst.text(
        0.99, -0.12,
        "Ranks reflect platform posting frequency, not research output.",
        transform=ax_inst.transAxes, fontsize=7.5, color="#555", ha="right", va="top",
    )

    # ── Shared region legend ──────────────────────────────────────────────────
    fig.legend(
        handles=[
            mpatches.Patch(color=col, label=reg)
            for reg, col in REGION_PALETTE.items()
            if reg != "Unknown"
        ],
        title="Region", fontsize=8, title_fontsize=9,
        loc="lower center", ncol=4,
        bbox_to_anchor=(0.5, -0.01), framealpha=0.9,
    )

    # ── Suptitle ──────────────────────────────────────────────────────────────
    fig.suptitle(
        "Observed Postdoctoral Job Postings — Conditions, Patterns & Diagnostics  [v2 dataset]\n"
        f"Postdoc-equivalent positions only (N = {n_total:,}; "
        f"faculty, PhD & unclassified titles excluded)",
        fontsize=11, fontweight="bold", y=1.005,
    )

    _save(fig, "figure2_v2")
    print("[fig2-v2] done")


# ══════════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("[load] reading analysis datasets …")

    def _load(path: Path, label: str) -> pd.DataFrame:
        if not path.exists():
            print(f"  [WARNING] {path.name} not found — using empty DataFrame")
            return pd.DataFrame()
        df = pd.read_csv(path, low_memory=False)
        print(f"  {label}: {len(df):,} records")
        return df

    df_geo  = _load(GEO_CSV,  "geography  ")
    df_sal  = _load(SAL_CSV,  "salary     ")
    df_time = _load(TIME_CSV, "time       ")

    # Full master for completeness comparisons
    df_full = _load(MASTER_V2, "master_v2  ")

    if df_geo.empty:
        print("[ERROR] geography dataset missing — cannot build figures.")
        raise SystemExit(1)

    # Verify expected columns
    for col in ["continent_region", "source", "country"]:
        if col not in df_geo.columns:
            print(f"  [WARNING] column missing from geography dataset: {col}")

    make_figure1_v2(df_geo, df_sal)
    make_figure2_v2(df_geo, df_sal, df_time, df_full)

    print("\n[done] v2 figures saved:")
    for stem in ["figure1_v2", "figure2_v2"]:
        for ext in ("png", "pdf"):
            p = FIG_DIR / f"{stem}.{ext}"
            print(f"  {p}  ({'exists' if p.exists() else 'MISSING'})")
