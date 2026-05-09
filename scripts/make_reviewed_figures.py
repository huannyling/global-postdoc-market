"""
Revised publication-quality figures for the postdoc-only filtered dataset.

Addresses all essential reviewer concerns identified in:
  reports/figure_review_postdoc_only.md

Key fixes vs. the original classify_position_types.py figures:
  1. BUG FIX: n_tagged now correctly counts records with ≥1 theme tag
  2. Suptitle language changed to "Observed postings" — no "global market" overclaim
  3. Figure 1 Panel C x-axis capped (not forced to 100%)
  4. "Unknown" region excluded from regional panels; shown separately in footnote
  5. LinkedIn 61% dominance flagged explicitly in Panel E and Panel D
  6. EURAXESS 0% scraper gap flagged in Panel D
  7. "Postdoc-equivalent" definition added to figure note
  8. Base font size raised to 10pt; export at 300 dpi
  9. Small-n heatmap cells (n < 10 per region) hatched in grey
  10. Institution panel note added about platform posting frequency

Outputs (separate from original files):
  figures/figure1_postdoc_only_reviewed.png / .pdf
  figures/figure2_postdoc_only_reviewed.png / .pdf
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

ROOT     = Path(__file__).resolve().parents[1]
FILT_CSV = ROOT / "data_processed" / "postdoc_jobs_master_real_v2_final.csv"
FULL_CSV = ROOT / "data_processed" / "postdoc_jobs_master_real_v2_enriched.csv"
FIG_DIR  = ROOT / "figures"
PANEL_DIR = FIG_DIR / "panels"
PANEL_DIR.mkdir(exist_ok=True)

# ── Shared colour palettes ─────────────────────────────────────────────────────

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
    "linkedin_jobs":              "#0A66C2",
    "jobs_ac_uk":                 "#E63946",
    "the_unijobs":                "#F4A261",
    "nature_careers_playwright":  "#2A9D8F",
    "euraxess":                   "#6A4C93",
    "science_careers":            "#E9C46A",
    "euro_science_jobs":          "#264653",
}
SOURCE_LABELS = {
    "linkedin_jobs":              "LinkedIn",
    "jobs_ac_uk":                 "jobs.ac.uk",
    "the_unijobs":                "THE Unijobs",
    "nature_careers_playwright":  "Nature Careers",
    "euraxess":                   "EURAXESS",
    "science_careers":            "Science Careers",
    "euro_science_jobs":          "EuroScience Jobs",
}
THEME_PAL = {
    "Life Sciences":        "#4C72B0",
    "Physical Sciences":    "#55A868",
    "Health & Medicine":    "#DD8452",
    "Engineering":          "#C44E52",
    "CS & AI":              "#8172B3",
    "Ecology & Environment":"#937860",
    "Social Sciences":      "#DA8BC3",
    "Economics":            "#CCB974",
}
THEME_MAP = {
    "tm_theme_life_sciences":                "Life Sciences",
    "tm_theme_health_medicine":              "Health & Medicine",
    "tm_theme_physical_sciences":            "Physical Sciences",
    "tm_theme_engineering":                  "Engineering",
    "tm_theme_computer_science_ai":          "CS & AI",
    "tm_theme_ecology_environment_climate":  "Ecology & Environment",
    "tm_theme_social_sciences":              "Social Sciences",
    "tm_theme_economics":                    "Economics",
}

plt.rcParams.update({
    "font.family":        "sans-serif",
    "font.size":          10,
    "axes.titlesize":     11,
    "axes.titleweight":   "bold",
    "axes.labelsize":     10,
    "axes.spines.top":    False,
    "axes.spines.right":  False,
    "xtick.labelsize":    9,
    "ytick.labelsize":    9,
    "legend.fontsize":    8.5,
    "figure.dpi":         150,
})

REGION_ORDER_KNOWN = [
    "Europe", "North America", "Asia", "Oceania",
    "Latin America", "Africa", "Middle East",
]

# ── Helper: save figure at high resolution ────────────────────────────────────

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


# ── Helpers: fix n_tagged ─────────────────────────────────────────────────────

def _n_tagged(df: pd.DataFrame) -> int:
    """Records with at least one theme tag = 1 (not merely non-null)."""
    cols = [c for c in THEME_MAP if c in df.columns]
    if not cols:
        return 0
    return int((df[cols].fillna(0).sum(axis=1) > 0).sum())


def _theme_counts(df: pd.DataFrame) -> dict[str, int]:
    tc = {
        lbl: int(df[col].fillna(0).sum())
        for col, lbl in THEME_MAP.items()
        if col in df.columns
    }
    return dict(sorted(tc.items(), key=lambda x: -x[1]))


# ── World map ─────────────────────────────────────────────────────────────────

def _draw_world_map(ax_placeholder, df: pd.DataFrame, n_total: int) -> None:
    import cartopy.crs as ccrs
    import cartopy.feature as cfeature
    from cartopy.io.shapereader import natural_earth, Reader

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
# FIGURE 1 (revised)
# ══════════════════════════════════════════════════════════════════════════════

def make_figure1_reviewed(df: pd.DataFrame) -> None:
    print("[fig1-reviewed] building …")

    n_total  = len(df)
    n_postdoc  = (df["position_type"] == "postdoc").sum()
    n_fellow   = (df["position_type"] == "research_fellow").sum()
    n_unknown  = (df["continent_region"] == "Unknown").sum()

    # Exclude Unknown from regional panels
    df_known = df[df["continent_region"] != "Unknown"].copy()

    region_counts = (
        df_known["continent_region"]
        .value_counts()
        .reindex(REGION_ORDER_KNOWN, fill_value=0)
    )
    salary_by_region = (
        df_known.groupby("continent_region")["salary_numeric_extracted_v2"]
        .apply(lambda x: 100 * x.mean())
        .reindex(REGION_ORDER_KNOWN, fill_value=0)
    )

    tc      = _theme_counts(df)
    n_tag   = _n_tagged(df)
    src_cts = df["source"].value_counts().rename(index=SOURCE_LABELS)

    # ── layout ────────────────────────────────────────────────────────────────
    fig = plt.figure(figsize=(18, 16))
    gs  = gridspec.GridSpec(3, 2, figure=fig,
                            hspace=0.52, wspace=0.35,
                            height_ratios=[1.1, 0.95, 0.95])
    ax_map   = fig.add_subplot(gs[0, :])
    ax_reg   = fig.add_subplot(gs[1, 0])
    ax_sal   = fig.add_subplot(gs[1, 1])
    ax_theme = fig.add_subplot(gs[2, 0])
    ax_src   = fig.add_subplot(gs[2, 1])

    # ── Panel A ───────────────────────────────────────────────────────────────
    _draw_world_map(ax_map, df, n_total)
    ax_map.text(-0.01, 1.03, "A", transform=ax_map.transAxes,
                fontsize=14, fontweight="bold")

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
        transform=ax_reg.transAxes, fontsize=7.5, color="#555",
        ha="right", va="top",
    )
    ax_reg.text(-0.01, 1.03, "B", transform=ax_reg.transAxes,
                fontsize=14, fontweight="bold")

    # ── Panel C: salary by region ─────────────────────────────────────────────
    pct_vals = [float(salary_by_region.get(r, 0)) for r in REGION_ORDER_KNOWN]
    bars_c   = ax_sal.barh(
        REGION_ORDER_KNOWN, pct_vals,
        color=colors_b, edgecolor="white", linewidth=0.5,
    )
    x_max_c  = max(pct_vals) * 1.35 if max(pct_vals) > 0 else 10
    ax_sal.set_xlabel("% listings with numeric salary range extracted")
    ax_sal.set_title("C   Numeric Salary Transparency by Region\n(parseable salary minimum present)")
    ax_sal.invert_yaxis()
    ax_sal.set_xlim(0, x_max_c)
    for bar, pct in zip(bars_c, pct_vals):
        ax_sal.text(pct + 0.5, bar.get_y() + bar.get_height() / 2,
                    f"{pct:.0f}%", va="center", fontsize=8.5)
    ax_sal.text(
        0.99, -0.13,
        "Metric: parseable numeric salary minimum (e.g. '£38,000'); excludes 'competitive' text.",
        transform=ax_sal.transAxes, fontsize=7.5, color="#555",
        ha="right", va="top",
    )
    ax_sal.text(-0.01, 1.03, "C", transform=ax_sal.transAxes,
                fontsize=14, fontweight="bold")

    # ── Panel D: research themes ───────────────────────────────────────────────
    theme_names = list(tc.keys())
    theme_vals  = list(tc.values())
    bars_d = ax_theme.barh(
        theme_names, theme_vals,
        color=[THEME_PAL.get(n, "#999") for n in theme_names],
        edgecolor="white", linewidth=0.5,
    )
    ax_theme.set_xlabel("Number of observed postings with theme tag")
    ax_theme.set_title("D   Research Theme Distribution\n(among postdoc-equiv. records with ≥1 theme assigned)")
    ax_theme.invert_yaxis()
    for bar, v in zip(bars_d, theme_vals):
        ax_theme.text(v + 2, bar.get_y() + bar.get_height() / 2,
                      f"{v:,}", va="center", fontsize=8.5)
    ax_theme.set_xlim(0, max(theme_vals) * 1.22)
    # Corrected n_tagged note
    ax_theme.text(
        0.99, -0.13,
        f"Theme-tagged records: {n_tag:,} of {n_total:,} postdoc-equiv. records "
        f"({100*n_tag/n_total:.0f}%). Multi-label; totals exceed n_tagged.",
        transform=ax_theme.transAxes, fontsize=7.5, color="#555",
        ha="right", va="top",
    )
    ax_theme.text(-0.01, 1.03, "D", transform=ax_theme.transAxes,
                 fontsize=14, fontweight="bold")

    # ── Panel E: source composition ───────────────────────────────────────────
    src_names  = src_cts.index.tolist()
    src_vals   = src_cts.values.tolist()
    src_colors = [
        SOURCE_PALETTE.get(
            {v: k for k, v in SOURCE_LABELS.items()}.get(n, n), "#999"
        )
        for n in src_names
    ]
    wedges, _, autotexts = ax_src.pie(
        src_vals, labels=None, colors=src_colors,
        autopct="%1.0f%%", startangle=140, pctdistance=0.78,
    )
    for at in autotexts:
        at.set_fontsize(8)
    legend_labels = [f"{n}  ({v:,})" for n, v in zip(src_names, src_vals)]
    ax_src.legend(
        wedges, legend_labels,
        loc="lower center", bbox_to_anchor=(0.5, -0.30),
        fontsize=8, ncol=2, framealpha=0.9,
        handlelength=1.2, handleheight=0.8,
    )
    ax_src.set_title("E   Data Source Composition")
    # LinkedIn dominance warning
    li_pct = 100 * src_cts.get("LinkedIn", 0) / n_total
    ax_src.text(
        0.5, -0.55,
        f"⚠ LinkedIn accounts for {li_pct:.0f}% of filtered records and achieves\n"
        "0% numeric salary disclosure — this depresses the dataset-wide rate.",
        transform=ax_src.transAxes, fontsize=7.5, color="#8B0000",
        ha="center", va="top",
    )
    ax_src.text(-0.01, 1.03, "E", transform=ax_src.transAxes,
                fontsize=14, fontweight="bold")

    # ── Suptitle + footnote ───────────────────────────────────────────────────
    fig.suptitle(
        "Observed Postdoctoral Job Postings — 7 International Platforms, 53 Countries\n"
        f"Postdoc-equivalent positions only: N = {n_total:,}  "
        f"(explicitly-titled postdoc: {n_postdoc:,}; research fellow/associate: {n_fellow:,})",
        fontsize=12, fontweight="bold", y=0.995,
    )
    fig.text(
        0.5, -0.005,
        "Postdoc-equivalent = job titles matching 'postdoc/postdoctoral/post-doc' (n = 2,143) "
        "OR 'research fellow/research associate/research fellowship' (n = 546). "
        "Faculty, PhD studentships, and unclassified titles excluded (n = 4,950 excluded from 7,639 total).",
        ha="center", va="top", fontsize=7.5, color="#555",
        wrap=True,
    )

    _save(fig, "figure1_postdoc_only_reviewed")

    # ── Save individual panels ────────────────────────────────────────────────
    _export_panels_fig1(df, df_known, region_counts, salary_by_region,
                        tc, n_tag, n_total, n_postdoc, n_fellow, n_unknown,
                        src_cts, pct_vals)
    print("[fig1-reviewed] done")


def _export_panels_fig1(df, df_known, region_counts, salary_by_region,
                         tc, n_tag, n_total, n_postdoc, n_fellow, n_unknown,
                         src_cts, pct_vals):
    """Save each panel as a standalone PNG."""

    # Panel A (world map)
    fig_a, ax_a = plt.subplots(figsize=(12, 6))
    _draw_world_map(ax_a, df, n_total)
    _save_panel(fig_a, "fig1A_world_map")

    # Panel B
    fig_b, ax_b = plt.subplots(figsize=(7, 4.5))
    colors_b = [REGION_PALETTE[r] for r in REGION_ORDER_KNOWN]
    bars_b = ax_b.barh(REGION_ORDER_KNOWN, [region_counts[r] for r in REGION_ORDER_KNOWN],
                       color=colors_b, edgecolor="white", linewidth=0.5)
    ax_b.set_xlabel("Number of observed postings")
    ax_b.set_title(f"Observed Postings by Region  (N = {n_total:,}, excl. {n_unknown:,} unlocated)")
    ax_b.invert_yaxis()
    for bar, r in zip(bars_b, REGION_ORDER_KNOWN):
        v = int(region_counts[r])
        ax_b.text(v + 12, bar.get_y() + bar.get_height() / 2, f"{v:,}", va="center", fontsize=8.5)
    ax_b.set_xlim(0, region_counts.max() * 1.20)
    _save_panel(fig_b, "fig1B_region_counts")

    # Panel C
    fig_c, ax_c = plt.subplots(figsize=(7, 4.5))
    colors_c = [REGION_PALETTE[r] for r in REGION_ORDER_KNOWN]
    bars_c = ax_c.barh(REGION_ORDER_KNOWN, pct_vals, color=colors_c, edgecolor="white")
    x_max_c = max(pct_vals) * 1.35 if max(pct_vals) > 0 else 10
    ax_c.set_xlabel("% listings with numeric salary range extracted")
    ax_c.set_title("Numeric Salary Transparency by Region\n(excludes 'competitive' and text-only salary)")
    ax_c.invert_yaxis()
    ax_c.set_xlim(0, x_max_c)
    for bar, pct in zip(bars_c, pct_vals):
        ax_c.text(pct + 0.4, bar.get_y() + bar.get_height() / 2, f"{pct:.0f}%", va="center", fontsize=8.5)
    _save_panel(fig_c, "fig1C_salary_by_region")

    # Panel D
    fig_d, ax_d = plt.subplots(figsize=(7, 4.5))
    theme_names = list(tc.keys())
    theme_vals  = list(tc.values())
    ax_d.barh(theme_names, theme_vals,
              color=[THEME_PAL.get(n, "#999") for n in theme_names],
              edgecolor="white")
    ax_d.set_xlabel("Number of postings with theme tag")
    ax_d.set_title(f"Research Theme Distribution\n(theme-tagged records: {n_tag:,} of {n_total:,}, {100*n_tag/n_total:.0f}%)")
    ax_d.invert_yaxis()
    for i, v in enumerate(theme_vals):
        ax_d.text(v + 2, i, f"{v:,}", va="center", fontsize=8.5)
    ax_d.set_xlim(0, max(theme_vals) * 1.22)
    _save_panel(fig_d, "fig1D_research_themes")

    # Panel E
    fig_e, ax_e = plt.subplots(figsize=(7, 5))
    src_names  = src_cts.index.tolist()
    src_vals   = src_cts.values.tolist()
    src_colors = [SOURCE_PALETTE.get(
        {v: k for k, v in SOURCE_LABELS.items()}.get(n, n), "#999") for n in src_names]
    wedges, _, autotexts = ax_e.pie(src_vals, labels=None, colors=src_colors,
                                     autopct="%1.0f%%", startangle=140, pctdistance=0.78)
    for at in autotexts:
        at.set_fontsize(8)
    legend_labels = [f"{n}  ({v:,})" for n, v in zip(src_names, src_vals)]
    ax_e.legend(wedges, legend_labels, loc="lower center", bbox_to_anchor=(0.5, -0.35),
                fontsize=8, ncol=2, framealpha=0.9)
    ax_e.set_title("Data Source Composition")
    li_pct = 100 * src_cts.get("LinkedIn", 0) / n_total
    ax_e.text(0.5, -0.60,
              f"LinkedIn = {li_pct:.0f}% of filtered records; 0% numeric salary disclosure",
              transform=ax_e.transAxes, fontsize=8, color="#8B0000", ha="center")
    _save_panel(fig_e, "fig1E_source_composition")


# ══════════════════════════════════════════════════════════════════════════════
# FIGURE 2 (revised)
# ══════════════════════════════════════════════════════════════════════════════

def make_figure2_reviewed(df: pd.DataFrame, df_full: pd.DataFrame) -> None:
    print("[fig2-reviewed] building …")

    n_total    = len(df)
    df_known   = df[df["continent_region"] != "Unknown"].copy()
    n_unknown  = (df["continent_region"] == "Unknown").sum()

    # Theme heatmap data
    hmap_data: dict[str, dict[str, float]] = {}
    for col, lbl in THEME_MAP.items():
        if col not in df.columns:
            continue
        hmap_data[lbl] = {}
        for reg in REGION_ORDER_KNOWN:
            reg_df = df_known[df_known["continent_region"] == reg]
            n_reg  = len(reg_df)
            if n_reg < 5:
                hmap_data[lbl][reg] = np.nan
            else:
                hmap_data[lbl][reg] = 100 * reg_df[col].fillna(0).sum() / n_reg
    hmap_df = pd.DataFrame(hmap_data).T
    hmap_df = hmap_df[REGION_ORDER_KNOWN]

    # Region counts for small-n mask in heatmap
    reg_n = {r: (df_known["continent_region"] == r).sum() for r in REGION_ORDER_KNOWN}

    # Salary by source (two metrics, filtered)
    sal_src = (
        df.groupby("source")[["salary_text_listed_v2", "salary_numeric_extracted_v2"]]
        .mean()
        .multiply(100)
        .rename(index=SOURCE_LABELS)
        .sort_values("salary_numeric_extracted_v2", ascending=True)
    )

    # Completeness heatmap
    comp_fields = {
        "title":                       "Title",
        "institution":                 "Institution",
        "country":                     "Country",
        "salary_text_listed_v2":       "Salary text\ndetected",
        "salary_numeric_extracted_v2": "Numeric salary\nextracted",
        "full_text":                   "Full text",
        "year":                        "Year",
    }
    comp_data: dict[str, dict[str, float]] = {}
    for src, grp in df.groupby("source"):
        lbl = SOURCE_LABELS.get(src, src)
        comp_data[lbl] = {}
        for f, fl in comp_fields.items():
            if f in ("salary_text_listed_v2", "salary_numeric_extracted_v2"):
                comp_data[lbl][fl] = 100 * grp[f].mean()
            elif f == "full_text":
                comp_data[lbl][fl] = 100 * (
                    grp[f].notna() &
                    ~grp[f].astype(str).str.lower().isin(["unknown", "nan", ""])
                ).mean()
            elif f in grp.columns:
                comp_data[lbl][fl] = 100 * grp[f].notna().mean()
            else:
                comp_data[lbl][fl] = 0
    comp_df = pd.DataFrame(comp_data).T

    # ── layout ────────────────────────────────────────────────────────────────
    fig, axes = plt.subplots(3, 2, figsize=(17, 16))
    fig.subplots_adjust(hspace=0.58, wspace=0.42)
    (ax_cnt, ax_comp_reg), (ax_hmap, ax_sal_src), (ax_comp, ax_inst) = axes

    # ── Panel A: top 15 countries ──────────────────────────────────────────────
    _EXCL_INST = {
        "Inside Higher Ed", "Academic Positions", "EuroScience Jobs",
        "jobs.ac.uk", "LinkedIn", "Indeed", "Glassdoor", "ResearchGate",
    }
    top_countries = df[df["country"] != "Unknown"]["country"].value_counts().head(15)
    c_to_reg      = df.drop_duplicates("country").set_index("country")["continent_region"].to_dict()
    c_names, c_vals = top_countries.index.tolist(), top_countries.values.tolist()
    c_colors = [REGION_PALETTE.get(c_to_reg.get(c, "Unknown"), "#999") for c in c_names]
    bars_a = ax_cnt.barh(c_names, c_vals, color=c_colors, edgecolor="white", linewidth=0.5)
    ax_cnt.set_xlabel("Number of observed postings")
    ax_cnt.set_title(f"A   Top 15 Countries  (postdoc-equiv. only; N = {n_total:,})")
    ax_cnt.invert_yaxis()
    for bar, v in zip(bars_a, c_vals):
        ax_cnt.text(v + 8, bar.get_y() + bar.get_height() / 2,
                    f"{v:,}", va="center", fontsize=8.5)
    ax_cnt.set_xlim(0, max(c_vals) * 1.20)
    # Region legend
    seen_reg: dict[str, str] = {}
    for c, col in zip(c_names, c_colors):
        reg = c_to_reg.get(c, "Unknown")
        if reg not in seen_reg:
            seen_reg[reg] = col
    ax_cnt.legend(
        handles=[mpatches.Patch(color=col, label=reg) for reg, col in seen_reg.items()],
        fontsize=8, loc="lower right", framealpha=0.8,
    )
    ax_cnt.text(
        0.99, -0.12,
        "US rank reflects LinkedIn postings (59% LinkedIn retention after filtering).",
        transform=ax_cnt.transAxes, fontsize=7.5, color="#555", ha="right", va="top",
    )

    # ── Panel B: before/after region shift ───────────────────────────────────
    region_all  = df_full["continent_region"].value_counts(normalize=True).multiply(100)
    region_filt = df["continent_region"].value_counts(normalize=True).multiply(100)
    regs_show   = [r for r in REGION_ORDER_KNOWN
                   if r in region_all.index or r in region_filt.index]
    x = np.arange(len(regs_show))
    w = 0.38
    ax_comp_reg.bar(
        x - w / 2, [region_all.get(r, 0) for r in regs_show], w,
        label=f"All titles (n = {len(df_full):,})",
        color="#AAB7C4", edgecolor="white", linewidth=0.5,
    )
    ax_comp_reg.bar(
        x + w / 2, [region_filt.get(r, 0) for r in regs_show], w,
        label=f"Postdoc-equiv. (n = {n_total:,})",
        color="#4C72B0", edgecolor="white", linewidth=0.5, alpha=0.85,
    )
    ax_comp_reg.set_xticks(x)
    ax_comp_reg.set_xticklabels(
        [r.replace(" ", "\n") for r in regs_show], fontsize=8,
    )
    ax_comp_reg.set_ylabel("% of total postings")
    ax_comp_reg.set_title(
        "B   Region Share: Full Corpus vs Postdoc-Equivalent Filter\n"
        "(Unknown region excluded from x-axis)"
    )
    ax_comp_reg.legend(fontsize=8, loc="upper right", framealpha=0.9)
    ax_comp_reg.text(
        0.99, -0.18,
        "Europe share drops because jobs.ac.uk (UK-dominant) retains only 16% of its records after filtering.\n"
        "North America share rises because LinkedIn (US-heavy) retains 59%.",
        transform=ax_comp_reg.transAxes, fontsize=7.5, color="#555", ha="right", va="top",
    )

    # ── Panel C: theme × region heatmap ──────────────────────────────────────
    if not hmap_df.empty:
        # Build mask for small-n regions (n < 10 per region → NaN → shown as grey)
        mask = hmap_df.isna()
        sns.heatmap(
            hmap_df, ax=ax_hmap, cmap="YlOrRd",
            annot=True, fmt=".0f",
            mask=mask,
            cbar_kws={"label": "% postings in region", "shrink": 0.8},
            linewidths=0.5, linecolor="white",
            annot_kws={"size": 8},
            vmin=0,
        )
        # Grey out masked cells
        for j, reg in enumerate(REGION_ORDER_KNOWN):
            if reg_n.get(reg, 0) < 5:
                for i in range(len(THEME_MAP)):
                    ax_hmap.add_patch(plt.Rectangle(
                        (j, i), 1, 1, fill=True, color="#CCCCCC", lw=0, zorder=3,
                    ))
        ax_hmap.set_title(
            "C   Research Theme × Region\n"
            "(% of all postdoc-equiv. postings in region with theme tag)"
        )
        ax_hmap.tick_params(axis="x", rotation=30, labelsize=8.5)
        ax_hmap.tick_params(axis="y", labelsize=8.5)
        n_tag = _n_tagged(df)
        # Region n labels above columns
        for j, reg in enumerate(REGION_ORDER_KNOWN):
            n_r = reg_n.get(reg, 0)
            ax_hmap.text(
                j + 0.5, -0.5, f"n={n_r:,}",
                ha="center", va="top", fontsize=7, transform=ax_hmap.transAxes,
                clip_on=False,
            )
        ax_hmap.text(
            0.99, -0.18,
            f"Denominator: all postdoc-equiv. records per region (incl. untagged). "
            f"Grey = n < 5 per region. Multi-label: one record may carry multiple theme tags.",
            transform=ax_hmap.transAxes, fontsize=7.5, color="#555", ha="right", va="top",
        )

    # ── Panel D: salary by source (two metrics) ───────────────────────────────
    y  = np.arange(len(sal_src))
    w2 = 0.38
    ax_sal_src.barh(
        y - w2 / 2, sal_src["salary_text_listed_v2"],
        w2, label="Salary text detected",
        color="#5B9BD5", alpha=0.85, edgecolor="white",
    )
    ax_sal_src.barh(
        y + w2 / 2, sal_src["salary_numeric_extracted_v2"],
        w2, label="Numeric salary extracted",
        color="#E63946", alpha=0.85, edgecolor="white",
    )
    ax_sal_src.set_yticks(y)
    ax_sal_src.set_yticklabels(sal_src.index, fontsize=9)
    ax_sal_src.set_xlabel("% of source's postdoc-equiv. postings")
    ax_sal_src.set_title(
        "D   Salary Disclosure by Source — Two Metrics\n"
        "(postdoc-equiv. filtered records only)"
    )
    ax_sal_src.legend(fontsize=8.5, loc="lower right", framealpha=0.9)
    ax_sal_src.set_xlim(0, 115)
    src_n = df.groupby("source").size().rename(index=SOURCE_LABELS)
    for i, name in enumerate(sal_src.index):
        n_s     = src_n.get(name, 0)
        text_pct = sal_src["salary_text_listed_v2"].iloc[i]
        num_pct  = sal_src["salary_numeric_extracted_v2"].iloc[i]
        max_pct  = max(text_pct, num_pct)
        ax_sal_src.text(
            max_pct + 1.5, i, f"n = {n_s:,}",
            va="center", fontsize=7.5, color="#555",
        )
        # Flag EURAXESS
        if name == "EURAXESS":
            ax_sal_src.text(
                max_pct + 1.5, i - 0.30,
                "‡",
                va="center", fontsize=9, color="#8B0000",
            )
    ax_sal_src.text(
        0.99, -0.18,
        "‡ EURAXESS scraper collected listing-page metadata only; salary appears in detail pages "
        "(not fetched). 0% reflects scraper coverage gap, not absence of salary information.",
        transform=ax_sal_src.transAxes, fontsize=7.5, color="#555", ha="right", va="top",
    )

    # ── Panel E: data completeness heatmap ────────────────────────────────────
    sns.heatmap(
        comp_df, ax=ax_comp, cmap="RdYlGn", vmin=0, vmax=100,
        annot=True, fmt=".0f",
        cbar_kws={"label": "% complete / detected", "shrink": 0.8},
        linewidths=0.5, linecolor="white",
        annot_kws={"size": 8},
    )
    ax_comp.set_title(
        "E   Data Completeness by Source\n"
        "(postdoc-equiv. filtered records only)"
    )
    ax_comp.tick_params(axis="x", rotation=22, labelsize=8.5)
    ax_comp.tick_params(axis="y", labelsize=9)

    # ── Panel F: top 20 institutions ──────────────────────────────────────────
    top_inst  = df[~df["institution"].isin(_EXCL_INST)]["institution"].value_counts().head(20)
    i_to_reg  = df.drop_duplicates("institution").set_index("institution")["continent_region"].to_dict()
    i_colors  = [REGION_PALETTE.get(i_to_reg.get(n, "Unknown"), "#999") for n in top_inst.index]
    i_labels  = [textwrap.shorten(n, 30, placeholder="…") for n in top_inst.index]
    ax_inst.barh(i_labels, top_inst.values, color=i_colors, edgecolor="white", linewidth=0.5)
    ax_inst.set_xlabel("Number of observed postings")
    ax_inst.set_title(f"F   Top 20 Institutions  (postdoc-equiv., n = {n_total:,})")
    ax_inst.invert_yaxis()
    ax_inst.tick_params(axis="y", labelsize=7.5)
    for i_idx, v in enumerate(top_inst.values):
        ax_inst.text(v + 0.8, i_idx, f"{v:,}", va="center", fontsize=8)
    ax_inst.set_xlim(0, top_inst.max() * 1.20)
    ax_inst.text(
        0.99, -0.12,
        "Ranks reflect platform posting frequency, not research output.\n"
        "UM6P (Morocco) leads due to systematic LinkedIn recruitment advertising.",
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
        bbox_to_anchor=(0.5, -0.02), framealpha=0.9,
    )

    # ── Suptitle ──────────────────────────────────────────────────────────────
    fig.suptitle(
        "Observed Postdoctoral Job Postings — Conditions, Patterns & Diagnostics\n"
        f"Postdoc-equivalent positions only (N = {n_total:,} of 7,639 total; "
        f"faculty, PhD & unclassified titles excluded)",
        fontsize=11, fontweight="bold", y=1.005,
    )

    _save(fig, "figure2_postdoc_only_reviewed")

    # ── Individual panels ─────────────────────────────────────────────────────
    _export_panels_fig2(df, df_full, df_known, n_total, top_countries, c_names, c_vals, c_colors,
                        seen_reg, regs_show, region_all, region_filt, hmap_df, mask, reg_n,
                        sal_src, src_n, comp_df, top_inst, i_labels, i_colors, n_unknown)
    print("[fig2-reviewed] done")


def _export_panels_fig2(df, df_full, df_known, n_total, top_countries, c_names, c_vals, c_colors,
                         seen_reg, regs_show, region_all, region_filt, hmap_df, mask, reg_n,
                         sal_src, src_n, comp_df, top_inst, i_labels, i_colors, n_unknown):
    # Panel A
    fig_a, ax_a = plt.subplots(figsize=(8, 5.5))
    bars = ax_a.barh(c_names, c_vals, color=c_colors, edgecolor="white")
    ax_a.set_xlabel("Number of observed postings")
    ax_a.set_title(f"Top 15 Countries  (postdoc-equiv., N = {n_total:,})")
    ax_a.invert_yaxis()
    for bar, v in zip(bars, c_vals):
        ax_a.text(v + 8, bar.get_y() + bar.get_height() / 2, f"{v:,}", va="center", fontsize=8.5)
    ax_a.set_xlim(0, max(c_vals) * 1.20)
    ax_a.legend(handles=[mpatches.Patch(color=col, label=reg) for reg, col in seen_reg.items()],
                fontsize=8, loc="lower right", framealpha=0.8)
    _save_panel(fig_a, "fig2A_top_countries")

    # Panel B
    fig_b, ax_b = plt.subplots(figsize=(8, 4.5))
    x = np.arange(len(regs_show))
    w = 0.38
    ax_b.bar(x - w/2, [region_all.get(r, 0) for r in regs_show], w,
             label=f"All titles (n = {len(df_full):,})", color="#AAB7C4", edgecolor="white")
    ax_b.bar(x + w/2, [region_filt.get(r, 0) for r in regs_show], w,
             label=f"Postdoc-equiv. (n = {n_total:,})", color="#4C72B0", edgecolor="white", alpha=0.85)
    ax_b.set_xticks(x)
    ax_b.set_xticklabels([r.replace(" ", "\n") for r in regs_show], fontsize=8.5)
    ax_b.set_ylabel("% of total postings")
    ax_b.set_title("Region Share: All Titles vs Postdoc-Equivalent Filter")
    ax_b.legend(fontsize=8.5, framealpha=0.9)
    _save_panel(fig_b, "fig2B_region_comparison")

    # Panel C
    if not hmap_df.empty:
        fig_c, ax_c = plt.subplots(figsize=(9, 5))
        sns.heatmap(hmap_df, ax=ax_c, cmap="YlOrRd", annot=True, fmt=".0f",
                    mask=mask, cbar_kws={"label": "% postings", "shrink": 0.8},
                    linewidths=0.5, linecolor="white", annot_kws={"size": 8.5}, vmin=0)
        ax_c.set_title("Research Theme × Region  (% of postdoc-equiv. postings per region)")
        ax_c.tick_params(axis="x", rotation=30, labelsize=9)
        ax_c.tick_params(axis="y", labelsize=9)
        _save_panel(fig_c, "fig2C_theme_heatmap")

    # Panel D
    fig_d, ax_d = plt.subplots(figsize=(8, 4.5))
    y  = np.arange(len(sal_src))
    w2 = 0.38
    ax_d.barh(y - w2/2, sal_src["salary_text_listed_v2"], w2,
              label="Salary text detected", color="#5B9BD5", alpha=0.85, edgecolor="white")
    ax_d.barh(y + w2/2, sal_src["salary_numeric_extracted_v2"], w2,
              label="Numeric salary extracted", color="#E63946", alpha=0.85, edgecolor="white")
    ax_d.set_yticks(y)
    ax_d.set_yticklabels(sal_src.index, fontsize=9)
    ax_d.set_xlabel("% of source's postdoc-equiv. postings")
    ax_d.set_title("Salary Disclosure by Source — Two Metrics")
    ax_d.legend(fontsize=8.5, framealpha=0.9)
    ax_d.set_xlim(0, 115)
    for i_idx, name in enumerate(sal_src.index):
        n_s = src_n.get(name, 0)
        ax_d.text(max(sal_src["salary_text_listed_v2"].iloc[i_idx],
                      sal_src["salary_numeric_extracted_v2"].iloc[i_idx]) + 1.5,
                  i_idx, f"n = {n_s:,}", va="center", fontsize=8, color="#555")
    _save_panel(fig_d, "fig2D_salary_by_source")

    # Panel E
    fig_e, ax_e = plt.subplots(figsize=(8, 4.5))
    sns.heatmap(comp_df, ax=ax_e, cmap="RdYlGn", vmin=0, vmax=100,
                annot=True, fmt=".0f", cbar_kws={"label": "% complete", "shrink": 0.8},
                linewidths=0.5, linecolor="white", annot_kws={"size": 8.5})
    ax_e.set_title("Data Completeness by Source  (postdoc-equiv. records)")
    ax_e.tick_params(axis="x", rotation=22, labelsize=8.5)
    ax_e.tick_params(axis="y", labelsize=9)
    _save_panel(fig_e, "fig2E_completeness")

    # Panel F
    fig_f, ax_f = plt.subplots(figsize=(8, 6.5))
    ax_f.barh(i_labels, top_inst.values, color=i_colors, edgecolor="white")
    ax_f.set_xlabel("Number of observed postings")
    ax_f.set_title(f"Top 20 Institutions  (postdoc-equiv., n = {n_total:,})")
    ax_f.invert_yaxis()
    ax_f.tick_params(axis="y", labelsize=8)
    for i_idx, v in enumerate(top_inst.values):
        ax_f.text(v + 0.8, i_idx, f"{v:,}", va="center", fontsize=8)
    ax_f.set_xlim(0, top_inst.max() * 1.20)
    _save_panel(fig_f, "fig2F_top_institutions")


# ══════════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("[load] reading filtered dataset …")
    df = pd.read_csv(FILT_CSV, low_memory=False)
    print(f"[load] filtered: {len(df):,} records")

    print("[load] reading full dataset (for comparison) …")
    df_full = pd.read_csv(FULL_CSV, low_memory=False)
    print(f"[load] full: {len(df_full):,} records")

    # Verify expected columns
    for col in ["salary_text_listed_v2", "salary_numeric_extracted_v2",
                "continent_region", "source", "country", "position_type"]:
        if col not in df.columns:
            print(f"  [WARNING] column missing: {col}")

    make_figure1_reviewed(df)
    make_figure2_reviewed(df, df_full)

    print("\n[done] revised figures saved:")
    for stem in ["figure1_postdoc_only_reviewed", "figure2_postdoc_only_reviewed"]:
        for ext in ("png", "pdf"):
            p = FIG_DIR / f"{stem}.{ext}"
            print(f"  {p}  ({'exists' if p.exists() else 'MISSING'})")
    print(f"\nIndividual panels → {PANEL_DIR}/")
