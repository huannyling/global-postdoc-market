"""
Publication-quality figures from v2 cleaned analysis datasets.
Target: Science Policy Forum submission standard.

Outputs:
  figures/figure1_v2_cleaned.png / .pdf
  figures/figure2_v2_cleaned.png / .pdf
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
FIG_DIR.mkdir(exist_ok=True)

GEO_CSV   = PROC_DIR / "analysis_geography_clean.csv"
SAL_CSV   = PROC_DIR / "analysis_salary_clean.csv"
TIME_CSV  = PROC_DIR / "analysis_time_clean.csv"

# ── Palettes ──────────────────────────────────────────────────────────────────
REGION_PALETTE = {
    "Europe":        "#4C72B0",
    "North America": "#DD8452",
    "Asia":          "#55A868",
    "Oceania":       "#C44E52",
    "Africa":        "#937860",
    "Latin America": "#8172B3",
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
REGION_ORDER = [
    "Europe", "North America", "Asia", "Oceania",
    "Africa", "Latin America", "Middle East",
]

# ── Global style ──────────────────────────────────────────────────────────────
plt.rcParams.update({
    "font.family":        "sans-serif",
    "font.size":          9,
    "axes.titlesize":     10,
    "axes.titleweight":   "normal",
    "axes.labelsize":     9,
    "axes.spines.top":    False,
    "axes.spines.right":  False,
    "axes.grid":          True,
    "grid.alpha":         0.2,
    "grid.linewidth":     0.4,
    "xtick.labelsize":    8,
    "ytick.labelsize":    8,
    "legend.fontsize":    8,
    "legend.framealpha":  0.85,
    "legend.edgecolor":   "#CCCCCC",
    "figure.dpi":         150,
    "savefig.dpi":        300,
    "patch.linewidth":    0.5,
})

# ── Excluded institution names (platform names / aggregators) ─────────────────
_EXCL_INST = {
    "Inside Higher Ed", "Academic Positions", "EuroScience Jobs",
    "jobs.ac.uk", "LinkedIn", "Indeed", "Glassdoor", "ResearchGate",
    "Times Higher Education",
}

# ── Institution name normalisation ─────────────────────────────────────────────
# Explicit map for names that need manual correction (CJK, Roman numerals, acronyms)
_EXPLICIT_NAMES: dict[str, str] = {
    "清华四川能源互联网研究院":
        "Tsinghua-Sichuan Energy Internet Res. Inst.",
    "MOHAMMED VI POLYTECHNIC UNIVERSITY":
        "Mohammed VI Polytechnic University",
    "SINGAPORE INSTITUTE OF TECHNOLOGY (SIT)":
        "Singapore Inst. of Technology (SIT)",
    "NEW YORK UNIVERSITY ABU DHABI":
        "New York University Abu Dhabi",
    "THE UNIVERSITY OF HONG KONG":
        "The University of Hong Kong",
    "UNIVERSITATEA DE MEDICINA SI FARMACIE IULIU HATIEGANU":
        "Univ. Medicine & Pharmacy, Cluj-Napoca",
}


def _norm_inst(name: str, maxlen: int = 40) -> str:
    name = str(name).strip()
    if name in _EXPLICIT_NAMES:
        return _EXPLICIT_NAMES[name]
    # Title-case remaining pure-uppercase names (preserves mixed-case like "CNRS - National …")
    stripped = name.replace(" ", "").replace("-", "").replace("(", "").replace(")", "").replace(".", "")
    if stripped.isupper():
        name = name.title()
    return textwrap.shorten(name, maxlen, placeholder="…")


# ── Helpers ───────────────────────────────────────────────────────────────────
def _letter(ax: plt.Axes, letter: str) -> None:
    ax.text(-0.09, 1.04, letter, transform=ax.transAxes,
            fontsize=12, fontweight="bold", va="top", ha="left")


def _save(fig: plt.Figure, stem: str) -> None:
    for ext in ("png", "pdf"):
        p = FIG_DIR / f"{stem}.{ext}"
        fig.savefig(p, dpi=300, bbox_inches="tight")
        print(f"  saved → {p}")
    plt.close(fig)


def _month_label(ym: str) -> str:
    """'2026-04' → 'Apr 2026'"""
    try:
        return pd.to_datetime(ym + "-01").strftime("%b %Y")
    except Exception:
        return ym


def _region_legend_handles(regions_present: list[str]) -> list[mpatches.Patch]:
    return [
        mpatches.Patch(color=REGION_PALETTE[r], label=r)
        for r in REGION_ORDER if r in regions_present
    ]


# ══════════════════════════════════════════════════════════════════════════════
# FIGURE 1
# ══════════════════════════════════════════════════════════════════════════════

def _world_map(ax: plt.Axes, df: pd.DataFrame, n_total: int) -> None:
    try:
        import cartopy.crs as ccrs
        import cartopy.feature as cfeature
        from cartopy.io.shapereader import natural_earth, Reader
    except ImportError:
        ax.text(0.5, 0.5, "cartopy not installed — map skipped",
                ha="center", va="center", transform=ax.transAxes, fontsize=9)
        return

    _NAME_FIX = {
        "United States":  "United States of America",
        "Hong Kong":      "Hong Kong S.A.R.",
        "Czech Republic": "Czechia",
    }
    country_counts = (
        df[df["country"].notna() & (df["country"] != "Unknown")]["country"]
        .value_counts()
        .rename(index=lambda n: _NAME_FIX.get(n, n))
    )
    country_counts = country_counts.groupby(level=0).sum()
    vmax = max(country_counts.max(), 10)
    cmap = plt.cm.YlOrRd
    norm = mcolors.LogNorm(vmin=1, vmax=vmax)

    ax_map = ax.figure.add_axes(
        ax.get_position(), projection=ccrs.Robinson(), label="cartopy_map",
    )
    ax.set_visible(False)
    ax_map.set_global()
    ax_map.add_feature(cfeature.OCEAN,     facecolor="#D6EAF8", zorder=0)
    ax_map.add_feature(cfeature.LAND,      facecolor="#F0F0F0", zorder=1)
    ax_map.add_feature(cfeature.BORDERS,   linewidth=0.3, edgecolor="#AAAAAA", zorder=3)
    ax_map.add_feature(cfeature.COASTLINE, linewidth=0.4, edgecolor="#888888", zorder=3)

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
                        fraction=0.030, pad=0.04, shrink=0.50)
    cbar.set_label("Observed postings (log scale)", fontsize=8)
    cbar.ax.tick_params(labelsize=7)
    ax_map.set_title(
        f"A.  Global distribution of observed postdoc-equivalent postings  (N = {n_total:,})",
        fontsize=10, pad=6,
    )


def make_figure1_cleaned(df_geo: pd.DataFrame, df_sal: pd.DataFrame) -> None:
    print("[fig1] building …")

    n_total   = len(df_geo)
    n_postdoc = (df_geo.get("position_type", pd.Series(dtype=str)) == "postdoc").sum()
    n_fellow  = (df_geo.get("position_type", pd.Series(dtype=str)) == "research_fellow").sum()
    n_unknown = (df_geo["continent_region"] == "Unknown").sum()
    df_known  = df_geo[df_geo["continent_region"] != "Unknown"].copy()

    region_counts = (
        df_known["continent_region"]
        .value_counts()
        .reindex(REGION_ORDER, fill_value=0)
    )

    # Salary transparency by region — non-LinkedIn sources only
    # (LinkedIn is shown per-source in Figure 2C; excluded here for Fig 1C regional comparison)
    if {"salary_numeric_extracted_v2", "continent_region"}.issubset(df_sal.columns):
        df_sal_regional = df_sal[df_sal["source"] != "linkedin_jobs"]
        df_sal_known = df_sal_regional[df_sal_regional["continent_region"].isin(REGION_ORDER)]
        sal_by_region = (
            df_sal_known.groupby("continent_region")["salary_numeric_extracted_v2"]
            .apply(lambda x: 100.0 * x.mean())
            .reindex(REGION_ORDER, fill_value=0)
        )
    else:
        sal_by_region = pd.Series(0.0, index=REGION_ORDER)

    # Source counts
    src_cts_raw = df_geo["source"].value_counts()
    src_cts = src_cts_raw.rename(index=SOURCE_LABELS)

    # ── Layout ────────────────────────────────────────────────────────────────
    fig = plt.figure(figsize=(13, 11))
    gs  = gridspec.GridSpec(3, 2, figure=fig,
                            hspace=0.52, wspace=0.38,
                            height_ratios=[1.1, 1.0, 0.85])
    ax_map = fig.add_subplot(gs[0, :])
    ax_reg = fig.add_subplot(gs[1, 0])
    ax_sal = fig.add_subplot(gs[1, 1])
    ax_src = fig.add_subplot(gs[2, :])

    colors_reg = [REGION_PALETTE[r] for r in REGION_ORDER]

    # Panel A: world map
    _world_map(ax_map, df_geo, n_total)

    # Panel B: postings by region
    vals_b = [int(region_counts[r]) for r in REGION_ORDER]
    bars_b = ax_reg.barh(REGION_ORDER, vals_b,
                         color=colors_reg, edgecolor="white", linewidth=0.5)
    ax_reg.invert_yaxis()
    ax_reg.set_xlabel("Number of observed postings")
    ax_reg.set_title("B.  Observed postings by region")
    for bar, v in zip(bars_b, vals_b):
        if v > 0:
            ax_reg.text(v + region_counts.max() * 0.015,
                        bar.get_y() + bar.get_height() / 2,
                        f"{v:,}", va="center", fontsize=8)
    ax_reg.set_xlim(0, region_counts.max() * 1.22)
    _letter(ax_reg, "B")

    # Panel C: numeric salary transparency by region
    pct_vals = [float(sal_by_region.get(r, 0)) for r in REGION_ORDER]
    bars_c = ax_sal.barh(REGION_ORDER, pct_vals,
                         color=colors_reg, edgecolor="white", linewidth=0.5)
    ax_sal.invert_yaxis()
    ax_sal.set_xlabel("% listings with numeric salary extracted")
    ax_sal.set_title("C.  Numeric salary transparency by region (non-LinkedIn sources)")
    x_max_c = max(pct_vals) * 1.35 if max(pct_vals) > 0 else 15
    ax_sal.set_xlim(0, x_max_c)
    for bar, pct in zip(bars_c, pct_vals):
        if pct > 0:
            ax_sal.text(pct + x_max_c * 0.015,
                        bar.get_y() + bar.get_height() / 2,
                        f"{pct:.0f}%", va="center", fontsize=8)
    _letter(ax_sal, "C")

    # Panel D: source composition
    src_names  = src_cts.index.tolist()
    src_vals   = src_cts.values.tolist()
    _label_to_key = {v: k for k, v in SOURCE_LABELS.items()}
    src_colors = [SOURCE_PALETTE.get(_label_to_key.get(n, n), "#999") for n in src_names]
    bars_d = ax_src.barh(src_names, src_vals,
                         color=src_colors, edgecolor="white", linewidth=0.5)
    ax_src.invert_yaxis()
    ax_src.set_xlabel("Number of observed postdoc-equivalent postings")
    ax_src.set_title("D.  Data source composition")
    for bar, v in zip(bars_d, src_vals):
        pct = 100 * v / n_total
        ax_src.text(v + max(src_vals) * 0.01,
                    bar.get_y() + bar.get_height() / 2,
                    f"{v:,}  ({pct:.0f}%)", va="center", fontsize=8)
    ax_src.set_xlim(0, max(src_vals) * 1.28)
    _letter(ax_src, "D")

    fig.suptitle(
        f"Postdoc-equivalent positions: N = {n_total:,}  "
        f"(postdoc: {n_postdoc:,}  ·  research fellow/associate: {n_fellow:,}  ·  "
        f"{n_unknown:,} records without country excluded from regional panels)",
        fontsize=9, color="#444444", y=0.995,
    )
    _save(fig, "figure1_v2_cleaned")
    print("[fig1] done")


# ══════════════════════════════════════════════════════════════════════════════
# FIGURE 2
# ══════════════════════════════════════════════════════════════════════════════

def _panel_time(ax: plt.Axes, df_time: pd.DataFrame) -> None:
    if df_time.empty or "posting_year_month" not in df_time.columns:
        ax.text(0.5, 0.5, "Insufficient verified posting-date coverage",
                ha="center", va="center", transform=ax.transAxes, fontsize=9)
        ax.set_title("B.  Posting volume by month")
        return

    n_time = len(df_time)
    pivot  = (
        df_time.groupby(["posting_year_month", "source"])
        .size()
        .unstack(fill_value=0)
    )
    pivot = pivot[pivot.sum().sort_values(ascending=False).index]
    pivot = pivot[pivot.sum(axis=1) > 0].sort_index()

    x      = np.arange(len(pivot))
    bottom = np.zeros(len(pivot))
    for src in pivot.columns:
        color = SOURCE_PALETTE.get(src, "#999")
        label = SOURCE_LABELS.get(src, src)
        vals  = pivot[src].values.astype(float)
        ax.bar(x, vals, bottom=bottom, color=color, label=label,
               edgecolor="none", width=0.65, alpha=0.88)
        bottom += vals

    ax.set_xticks(x)
    ax.set_xticklabels([_month_label(str(pivot.index[i])) for i in range(len(pivot))],
                       rotation=0, ha="center", fontsize=8)
    ax.set_ylabel("Postings per month")
    ax.set_title(
        f"B.  Posting volume — {len(pivot)}-month snapshot  (n = {n_time:,}, verified dates only)"
    )
    ax.legend(fontsize=7.5, loc="upper left", ncol=1, handlelength=1.0)
    _letter(ax, "B")


def make_figure2_cleaned(df_geo: pd.DataFrame, df_sal: pd.DataFrame,
                          df_time: pd.DataFrame) -> None:
    print("[fig2] building …")

    n_total  = len(df_geo)
    n_unknown = (df_geo["continent_region"] == "Unknown").sum()

    time_coverage = 100 * len(df_time) / n_total if n_total > 0 else 0
    include_time  = time_coverage >= 20
    print(f"  time_coverage: {time_coverage:.1f}% → panel {'INCLUDED' if include_time else 'DROPPED'}")

    # ── Panel A data: top 15 countries ────────────────────────────────────────
    top_countries = (
        df_geo[df_geo["country"].notna() & (df_geo["country"] != "Unknown")]
        ["country"].value_counts().head(15)
    )
    c_to_reg = (
        df_geo[df_geo["country"].notna()]
        .drop_duplicates("country")
        .set_index("country")["continent_region"]
        .to_dict()
    )
    c_names  = top_countries.index.tolist()
    c_vals   = top_countries.values.tolist()
    c_colors = [REGION_PALETTE.get(c_to_reg.get(c, "Unknown"), "#999") for c in c_names]

    # ── Panel C data: salary by source (cleaned) ──────────────────────────────
    sal_cols = [c for c in ["salary_text_listed_v2", "salary_numeric_extracted_v2"]
                if c in df_sal.columns]
    if sal_cols:
        sal_src = (
            df_sal.groupby("source")[sal_cols]
            .mean().multiply(100)
            .rename(index=SOURCE_LABELS)
        )
        if "salary_numeric_extracted_v2" in sal_src.columns:
            sal_src = sal_src.sort_values("salary_numeric_extracted_v2", ascending=True)
        src_n_sal = df_sal.groupby("source").size().rename(index=SOURCE_LABELS)
    else:
        sal_src   = pd.DataFrame()
        src_n_sal = pd.Series(dtype=int)

    # ── Panel D data: data completeness heatmap ────────────────────────────────
    comp_fields = {
        "title":                       "Title",
        "institution":                 "Institution",
        "country":                     "Country",
        "salary_text_listed_v2":       "Salary text",
        "salary_numeric_extracted_v2": "Numeric salary",
        "full_text":                   "Full text",
        "posting_date":                "Any date",
    }
    if "date_source_type" in df_geo.columns:
        comp_fields["_true_date"] = "True date"

    comp_data: dict[str, dict[str, float]] = {}
    for src, grp in df_geo.groupby("source"):
        lbl = SOURCE_LABELS.get(src, src)
        comp_data[lbl] = {}
        for f, fl in comp_fields.items():
            if f == "_true_date":
                comp_data[lbl][fl] = (
                    100 * (grp["date_source_type"] == "posting_date").mean()
                    if "date_source_type" in grp.columns else 0.0
                )
                continue
            if f not in grp.columns:
                comp_data[lbl][fl] = 0.0
                continue
            if f in ("salary_text_listed_v2", "salary_numeric_extracted_v2"):
                comp_data[lbl][fl] = 100 * grp[f].mean()
            elif f == "full_text":
                comp_data[lbl][fl] = 100 * (
                    grp[f].notna()
                    & ~grp[f].astype(str).str.strip().str.lower().isin(
                        ["unknown", "nan", "none", ""])
                    & (grp[f].astype(str).str.len() >= 100)
                ).mean()
            elif f == "posting_date":
                comp_data[lbl][fl] = 100 * pd.to_datetime(grp[f], errors="coerce").notna().mean()
            else:
                comp_data[lbl][fl] = 100 * grp[f].notna().mean()
    comp_df = pd.DataFrame(comp_data).T
    # Sort rows by descending overall completeness
    comp_df = comp_df.loc[comp_df.mean(axis=1).sort_values(ascending=False).index]

    # ── Panel E data: top 20 institutions ─────────────────────────────────────
    top_inst = (
        df_geo[~df_geo["institution"].isin(_EXCL_INST)]
        ["institution"].value_counts().head(20)
    )
    i_to_reg = (
        df_geo[~df_geo["institution"].isin(_EXCL_INST)]
        .drop_duplicates("institution")
        .set_index("institution")["continent_region"]
        .to_dict()
    )
    i_labels = [_norm_inst(n) for n in top_inst.index]
    i_colors = [REGION_PALETTE.get(i_to_reg.get(n, "Unknown"), "#999") for n in top_inst.index]

    # ── Layout: 3 rows × 2 cols; Panel E spans full width ────────────────────
    fig = plt.figure(figsize=(14, 17))
    gs  = gridspec.GridSpec(3, 2, figure=fig,
                            hspace=0.58, wspace=0.40,
                            height_ratios=[0.95, 0.95, 1.10])
    ax_cnt  = fig.add_subplot(gs[0, 0])
    ax_time = fig.add_subplot(gs[0, 1])
    ax_sal  = fig.add_subplot(gs[1, 0])
    ax_comp = fig.add_subplot(gs[1, 1])
    ax_inst = fig.add_subplot(gs[2, :])   # full width

    # ── Panel A: top 15 countries ──────────────────────────────────────────────
    bars_a = ax_cnt.barh(c_names, c_vals,
                         color=c_colors, edgecolor="white", linewidth=0.5)
    ax_cnt.invert_yaxis()
    ax_cnt.set_xlabel("Number of observed postings")
    ax_cnt.set_title(f"A.  Top 15 countries  (postdoc-equivalent, N = {n_total:,})")
    for bar, v in zip(bars_a, c_vals):
        ax_cnt.text(v + max(c_vals) * 0.015,
                    bar.get_y() + bar.get_height() / 2,
                    f"{v:,}", va="center", fontsize=8)
    ax_cnt.set_xlim(0, max(c_vals) * 1.22)
    # Region legend inside panel
    seen_reg: dict[str, str] = {}
    for c, col in zip(c_names, c_colors):
        reg = c_to_reg.get(c, "Unknown")
        if reg not in seen_reg and reg != "Unknown":
            seen_reg[reg] = col
    ax_cnt.legend(
        handles=[mpatches.Patch(color=col, label=reg) for reg, col in seen_reg.items()],
        fontsize=7, loc="lower right", ncol=1, handlelength=1.0,
    )
    _letter(ax_cnt, "A")

    # ── Panel B: time distribution ────────────────────────────────────────────
    if include_time:
        _panel_time(ax_time, df_time)
    else:
        ax_time.text(
            0.5, 0.5,
            f"Panel excluded:\nonly {time_coverage:.1f}% of records\nhave verified posting dates\n(threshold: 20%)",
            ha="center", va="center", transform=ax_time.transAxes,
            fontsize=9, color="#555",
            bbox=dict(boxstyle="round,pad=0.5", facecolor="#f5f5f5", alpha=0.8),
        )
        ax_time.set_title("B.  Posting volume by month — excluded")
        ax_time.axis("off")

    # ── Panel C: salary disclosure by source ───────────────────────────────────
    if not sal_src.empty:
        y   = np.arange(len(sal_src))
        w   = 0.36
        col_text = "salary_text_listed_v2"
        col_num  = "salary_numeric_extracted_v2"
        if col_text in sal_src.columns:
            ax_sal.barh(y - w / 2, sal_src[col_text], w,
                        label="Salary text detected",
                        color="#5B9BD5", alpha=0.85, edgecolor="white")
        if col_num in sal_src.columns:
            ax_sal.barh(y + w / 2, sal_src[col_num], w,
                        label="Numeric salary extracted",
                        color="#E63946", alpha=0.85, edgecolor="white")
        ax_sal.set_yticks(y)
        ax_sal.set_yticklabels(sal_src.index, fontsize=8.5)
        ax_sal.set_xlabel("% of source's postdoc-equivalent postings")
        ax_sal.set_title("C.  Salary disclosure by source")
        ax_sal.legend(fontsize=7.5, loc="lower right", ncol=1, handlelength=1.0)
        ax_sal.set_xlim(0, 115)
        for i, name in enumerate(sal_src.index):
            n_s  = int(src_n_sal.get(name, 0))
            vals = [sal_src[c].iloc[i] for c in sal_cols if c in sal_src.columns]
            ax_sal.text(max(vals, default=0) + 2, i,
                        f"n = {n_s:,}", va="center", fontsize=7, color="#555")
    else:
        ax_sal.text(0.5, 0.5, "Salary columns not found",
                    ha="center", va="center", transform=ax_sal.transAxes)
        ax_sal.set_title("C.  Salary disclosure by source")
    _letter(ax_sal, "C")

    # ── Panel D: data completeness heatmap ────────────────────────────────────
    if not comp_df.empty:
        sns.heatmap(
            comp_df, ax=ax_comp, cmap="RdYlGn", vmin=0, vmax=100,
            annot=True, fmt=".0f",
            cbar_kws={"label": "% complete / detected", "shrink": 0.85},
            linewidths=0.5, linecolor="white",
            annot_kws={"size": 7.5},
        )
        ax_comp.tick_params(axis="x", rotation=30, labelsize=7.5)
        ax_comp.tick_params(axis="y", labelsize=8)
        ax_comp.set_xlabel("")
        ax_comp.set_ylabel("")
    ax_comp.set_title("D.  Data completeness by source")
    _letter(ax_comp, "D")

    # ── Panel E: top 20 institutions (full width) ──────────────────────────────
    bars_e = ax_inst.barh(i_labels, top_inst.values,
                          color=i_colors, edgecolor="white", linewidth=0.5)
    ax_inst.invert_yaxis()
    ax_inst.set_xlabel("Number of observed postings")
    ax_inst.set_title(f"E.  Top 20 institutions  (postdoc-equivalent, N = {n_total:,})")
    ax_inst.tick_params(axis="y", labelsize=8)
    for i_idx, v in enumerate(top_inst.values):
        ax_inst.text(v + top_inst.max() * 0.008, i_idx,
                     f"{v:,}", va="center", fontsize=8)
    ax_inst.set_xlim(0, top_inst.max() * 1.16)
    # Region legend
    regions_in_inst = list(dict.fromkeys(
        i_to_reg.get(n, "Unknown") for n in top_inst.index if i_to_reg.get(n, "Unknown") != "Unknown"
    ))
    ax_inst.legend(
        handles=_region_legend_handles(regions_in_inst),
        fontsize=7.5, loc="lower right", ncol=2, handlelength=1.0,
    )
    _letter(ax_inst, "E")

    _save(fig, "figure2_v2_cleaned")
    print("[fig2] done")


# ══════════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    def _load(path: Path, label: str) -> pd.DataFrame:
        if not path.exists():
            print(f"  [WARNING] {path.name} missing — using empty frame")
            return pd.DataFrame()
        df = pd.read_csv(path, low_memory=False)
        print(f"  {label}: {len(df):,} records")
        return df

    print("[load] reading cleaned analysis datasets …")
    df_geo  = _load(GEO_CSV,  "geography_clean")
    df_sal  = _load(SAL_CSV,  "salary_clean   ")
    df_time = _load(TIME_CSV, "time_clean     ")

    if df_geo.empty:
        raise SystemExit("[ERROR] geography_clean.csv missing")

    ap_check = (df_geo["continent_region"] == "Asia-Pacific").sum()
    if ap_check:
        print(f"  [WARNING] {ap_check} 'Asia-Pacific' records still present")

    make_figure1_cleaned(df_geo, df_sal)
    make_figure2_cleaned(df_geo, df_sal, df_time)

    print("\n[done] figures:")
    for stem in ["figure1_v2_cleaned", "figure2_v2_cleaned"]:
        for ext in ("png", "pdf"):
            p = FIG_DIR / f"{stem}.{ext}"
            print(f"  {p}  ({'exists' if p.exists() else 'MISSING'})")
