"""
Build analysis-ready dataset and generate publication figures from real scraped data.

Outputs:
  data_processed/postdoc_jobs_master_real.csv
  data_processed/data_summary_real.md
  figures/figure1_real_data.png / .pdf
  figures/figure2_real_data.png / .pdf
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

# ── paths ──────────────────────────────────────────────────────────────────────
ROOT = Path(__file__).resolve().parents[1]
MASTER_IN  = ROOT / "data_processed" / "postdoc_jobs_master_clean.csv"
MASTER_OUT = ROOT / "data_processed" / "postdoc_jobs_master_real.csv"
FIG_DIR    = ROOT / "figures"
SUMMARY_OUT = ROOT / "data_processed" / "data_summary_real.md"
FIG_DIR.mkdir(exist_ok=True)

# ── colour palette ─────────────────────────────────────────────────────────────
REGION_PALETTE = {
    "Europe":        "#4C72B0",
    "North America": "#DD8452",
    "Asia":          "#55A868",
    "Oceania":       "#C44E52",
    "Latin America": "#8172B3",
    "Africa":        "#937860",
    "Middle East":   "#DA8BC3",
    "Unknown":       "#8C8C8C",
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
THEME_PALETTE = {
    "Life Sciences":          "#4C72B0",
    "Health & Medicine":      "#DD8452",
    "Physical Sciences":      "#55A868",
    "Engineering":            "#C44E52",
    "CS & AI":                "#8172B3",
    "Ecology & Environment":  "#937860",
    "Social Sciences":        "#DA8BC3",
    "Economics":              "#CCB974",
}

# ── figure style ───────────────────────────────────────────────────────────────
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.size": 9,
    "axes.titlesize": 10,
    "axes.titleweight": "bold",
    "axes.labelsize": 9,
    "axes.spines.top": False,
    "axes.spines.right": False,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 8,
    "figure.dpi": 150,
})


# ══════════════════════════════════════════════════════════════════════════════
# 1. Build clean dataset
# ══════════════════════════════════════════════════════════════════════════════

def build_real_dataset() -> pd.DataFrame:
    print("[build] loading master_clean.csv …")
    df = pd.read_csv(MASTER_IN, low_memory=False)
    print(f"[build] loaded {len(df):,} records, {df.shape[1]} columns")

    # ── salary_numeric: True only when an actual salary_min was parsed ─────────
    # salary_listed in raw data means "any salary text present" (not numeric).
    # Nature Careers e.g. returns "Competitive" which sets salary_listed=True
    # but no numeric value. Use salary_min.notna() for rigorous transparency.
    df["salary_numeric"] = df["salary_min"].notna()

    # Keep normalised salary_listed for reference (any text mention)
    def norm_salary_listed(v):
        if pd.isna(v):
            return False
        s = str(v).strip().lower()
        return s in ("yes", "true", "1")

    df["salary_listed"] = df["salary_listed"].map(norm_salary_listed)

    # ── normalise continent_region ─────────────────────────────────────────────
    # "Americas" from base_playwright.py parse_location() means the scraper
    # detected a US/Canada-style location but returned "Americas" instead of
    # "North America". Fix by checking country.
    _NORTH_AMERICA = {"United States", "Canada", "Mexico", "Puerto Rico",
                      "Cuba", "Jamaica", "Haiti", "Dominican Republic",
                      "Guatemala", "Belize", "Honduras", "El Salvador",
                      "Nicaragua", "Costa Rica", "Panama"}

    def norm_region(row):
        v = row["continent_region"]
        country = row.get("country", "")
        if pd.isna(v):
            return "Unknown"
        v = str(v).strip()
        if v == "Americas":
            return "North America" if country in _NORTH_AMERICA else "Latin America"
        if v == "South America":
            return "Latin America"
        if v in ("Middle East",):
            return "Middle East"
        return v

    df["continent_region"] = df.apply(norm_region, axis=1)

    # ── boolean theme columns ──────────────────────────────────────────────────
    tm_bool = [c for c in df.columns if c.startswith("tm_") and df[c].isin(["yes","no"]).any()]
    for c in tm_bool:
        df[c] = df[c].map(lambda x: True if str(x).lower() == "yes" else (
                           False if str(x).lower() == "no" else np.nan))

    # ── year: keep only plausible values ──────────────────────────────────────
    df["year"] = pd.to_numeric(df["year"], errors="coerce")
    df.loc[~df["year"].isin([2020,2021,2022,2023,2024,2025,2026]), "year"] = np.nan

    # ── deduplicate by URL (exact) then title+institution ─────────────────────
    before = len(df)
    df = df.drop_duplicates(subset=["url"], keep="first")
    # also drop where title+institution exactly match (same ad posted twice)
    df = df.drop_duplicates(
        subset=["title","institution"],
        keep="first"
    )
    print(f"[build] deduplication: {before:,} → {len(df):,} records")

    # ── keep only records with title AND (institution OR country) ─────────────
    mask = df["title"].notna() & (df["institution"].notna() | df["country"].notna())
    df = df[mask].copy()
    print(f"[build] after quality filter: {len(df):,} records")

    # ── save ──────────────────────────────────────────────────────────────────
    df.to_csv(MASTER_OUT, index=False)
    print(f"[build] saved → {MASTER_OUT}  ({len(df):,} rows × {df.shape[1]} cols)")
    return df


# ══════════════════════════════════════════════════════════════════════════════
# 2. Summary statistics
# ══════════════════════════════════════════════════════════════════════════════

def print_summary(df: pd.DataFrame) -> None:
    print("\n══════ SUMMARY ══════")
    print(f"  Total records      : {len(df):,}")
    print(f"  Sources            : {df['source'].nunique()}")
    print(f"  Countries          : {df['country'].nunique()}")
    print(f"  continent_region   : {df['continent_region'].value_counts().to_dict()}")
    print(f"  salary_numeric (%) : {df['salary_numeric'].mean()*100:.1f}%")
    theme_cols = [c for c in df.columns if c.startswith("tm_theme_")]
    any_theme = df[theme_cols].any(axis=1).sum() if theme_cols else 0
    print(f"  Records with theme : {any_theme:,}")
    print(f"  year coverage      : {df['year'].notna().mean()*100:.1f}%")
    yr = df["year"].value_counts().sort_index()
    print(f"  Year distribution  : {yr.to_dict()}")
    print("═════════════════════\n")


# ══════════════════════════════════════════════════════════════════════════════
# 3. Helper: country → Natural Earth name mapping
# ══════════════════════════════════════════════════════════════════════════════

_NAME_FIX = {
    "United States":           "United States of America",
    "Hong Kong":               "Hong Kong S.A.R.",
    "South Korea":             "South Korea",
    "North Korea":             "North Korea",
    "Czech Republic":          "Czechia",
    "Macedonia":               "North Macedonia",
    "Burma":                   "Myanmar",
    "Taiwan":                  "Taiwan",
    "Palestine":               "Palestine",
    "Russia":                  "Russia",
    "Bolivia":                 "Bolivia",
    "Venezuela":               "Venezuela",
    "Iran":                    "Iran",
    "Syria":                   "Syria",
    "Congo":                   "Republic of the Congo",
    "Democratic Republic of the Congo": "Democratic Republic of the Congo",
    "Tanzania":                "United Republic of Tanzania",
    "Ivory Coast":             "Ivory Coast",
    "Cape Verde":              "Cape Verde",
    "São Tomé and Príncipe":   "São Tomé and Príncipe",
    "Swaziland":               "eSwatini",
    "Macao":                   "Macao S.A.R",
}

def fix_country_name(name: str) -> str:
    return _NAME_FIX.get(name, name)


# ══════════════════════════════════════════════════════════════════════════════
# 4. Figure 1: Global Overview
# ══════════════════════════════════════════════════════════════════════════════

def make_figure1(df: pd.DataFrame) -> None:
    print("[fig1] building …")

    # ── precompute ─────────────────────────────────────────────────────────────
    region_order = ["Europe","North America","Asia","Oceania","Latin America","Africa","Middle East","Unknown"]
    region_counts = df["continent_region"].value_counts().reindex(region_order, fill_value=0)

    salary_by_region = (
        df.groupby("continent_region")["salary_numeric"]
        .apply(lambda x: 100 * x.mean())
        .reindex(region_order, fill_value=0)
    )

    # Theme counts
    theme_map = {
        "tm_theme_life_sciences":              "Life Sciences",
        "tm_theme_health_medicine":            "Health & Medicine",
        "tm_theme_physical_sciences":          "Physical Sciences",
        "tm_theme_engineering":                "Engineering",
        "tm_theme_computer_science_ai":        "CS & AI",
        "tm_theme_ecology_environment_climate":"Ecology & Environment",
        "tm_theme_social_sciences":            "Social Sciences",
        "tm_theme_economics":                  "Economics",
    }
    theme_counts = {
        label: df[col].sum() for col, label in theme_map.items() if col in df.columns
    }
    theme_counts = dict(sorted(theme_counts.items(), key=lambda x: -x[1]))

    # Source display names
    source_labels = {
        "linkedin_jobs":              "LinkedIn",
        "jobs_ac_uk":                 "jobs.ac.uk",
        "the_unijobs":                "THE Unijobs",
        "nature_careers_playwright":  "Nature Careers",
        "euraxess":                   "EURAXESS",
        "science_careers":            "Science Careers",
        "euro_science_jobs":          "EuroScience Jobs",
    }
    source_counts = df["source"].value_counts().rename(index=source_labels)

    # Top countries
    top_countries = (
        df[df["country"] != "Unknown"]["country"]
        .value_counts().head(15)
    )

    # ── layout: 3 rows × 2 cols, row0 is map spanning both ────────────────────
    fig = plt.figure(figsize=(18, 15))
    gs = gridspec.GridSpec(3, 2, figure=fig,
                           hspace=0.45, wspace=0.35,
                           height_ratios=[1.1, 0.9, 0.9])

    ax_map   = fig.add_subplot(gs[0, :])      # full-width map
    ax_reg   = fig.add_subplot(gs[1, 0])      # regional distribution
    ax_sal   = fig.add_subplot(gs[1, 1])      # salary transparency
    ax_theme = fig.add_subplot(gs[2, 0])      # research themes
    ax_src   = fig.add_subplot(gs[2, 1])      # source composition

    panel_labels = {"ax_map": "A", "ax_reg": "B",
                    "ax_sal": "C", "ax_theme": "D", "ax_src": "E"}

    # ── Panel A: World choropleth ──────────────────────────────────────────────
    _draw_world_map(ax_map, df)
    ax_map.text(-0.01, 1.02, "A", transform=ax_map.transAxes,
                fontsize=13, fontweight="bold")

    # ── Panel B: Regional distribution ────────────────────────────────────────
    colors_reg = [REGION_PALETTE.get(r, "#999") for r in region_order]
    bars = ax_reg.barh(
        [r for r in region_order],
        [region_counts[r] for r in region_order],
        color=colors_reg, edgecolor="white", linewidth=0.5
    )
    ax_reg.set_xlabel("Number of postings")
    ax_reg.set_title("B  Postings by Region")
    ax_reg.invert_yaxis()
    for bar, r in zip(bars, region_order):
        v = region_counts[r]
        ax_reg.text(v + 30, bar.get_y() + bar.get_height()/2,
                    f"{v:,}", va="center", fontsize=8)
    ax_reg.set_xlim(0, region_counts.max() * 1.18)

    # ── Panel C: Salary transparency by region ─────────────────────────────────
    pct_vals = [salary_by_region.get(r, 0) for r in region_order]
    bar_colors = [REGION_PALETTE.get(r, "#999") for r in region_order]
    bars2 = ax_sal.barh(region_order, pct_vals, color=bar_colors,
                         edgecolor="white", linewidth=0.5)
    ax_sal.set_xlabel("% listings with numeric salary range listed")
    ax_sal.set_title("C  Salary Transparency by Region\n(numeric range only)")
    ax_sal.invert_yaxis()
    ax_sal.set_xlim(0, 100)
    for bar, pct in zip(bars2, pct_vals):
        ax_sal.text(pct + 1, bar.get_y() + bar.get_height()/2,
                    f"{pct:.0f}%", va="center", fontsize=8)

    # ── Panel D: Research themes ───────────────────────────────────────────────
    theme_names = list(theme_counts.keys())
    theme_vals  = list(theme_counts.values())
    tcolors = [THEME_PALETTE.get(n, "#999") for n in theme_names]
    bars3 = ax_theme.barh(theme_names, theme_vals, color=tcolors,
                           edgecolor="white", linewidth=0.5)
    ax_theme.set_xlabel("Number of postings (with theme tag)")
    ax_theme.set_title("D  Research Theme Distribution")
    ax_theme.invert_yaxis()
    for bar, v in zip(bars3, theme_vals):
        ax_theme.text(v + 5, bar.get_y() + bar.get_height()/2,
                      f"{v:,}", va="center", fontsize=8)
    ax_theme.set_xlim(0, max(theme_vals) * 1.2)
    n_themed = sum(theme_vals)
    n_total = len(df)
    ax_theme.text(0.98, 0.02, f"Note: {n_themed:,} of {n_total:,} records\nhave theme tags",
                  transform=ax_theme.transAxes, fontsize=7.5, ha="right", va="bottom",
                  color="#666")

    # ── Panel E: Source composition ────────────────────────────────────────────
    src_names = source_counts.index.tolist()
    src_vals  = source_counts.values.tolist()
    src_colors = [SOURCE_PALETTE.get(
        {v: k for k, v in source_labels.items()}.get(n, n), "#999"
    ) for n in src_names]

    wedges, _, autotexts = ax_src.pie(
        src_vals,
        labels=None,                # no inline labels — use legend instead
        colors=src_colors,
        autopct="%1.0f%%",
        startangle=140,
        pctdistance=0.78,
    )
    for at in autotexts:
        at.set_fontsize(7.5)
    # Legend below the pie with source name + count on separate lines
    legend_labels = [f"{n}  ({v:,})" for n, v in zip(src_names, src_vals)]
    ax_src.legend(
        wedges, legend_labels,
        loc="lower center",
        bbox_to_anchor=(0.5, -0.28),
        fontsize=7.5,
        ncol=2,
        framealpha=0.9,
        handlelength=1.2,
        handleheight=0.8,
    )
    ax_src.set_title("E  Data Source Composition")

    # ── overall title ──────────────────────────────────────────────────────────
    fig.suptitle(
        f"Global Postdoctoral Job Market — Structural Overview\n"
        f"N = {len(df):,} postings across {df['country'].nunique()} countries "
        f"({df['source'].nunique()} sources)",
        fontsize=12, fontweight="bold", y=0.98
    )

    _save_figure(fig, "figure1_real_data")
    print("[fig1] done")


def _draw_world_map(ax, df: pd.DataFrame) -> None:
    """Draw choropleth on ax using cartopy."""
    import cartopy.crs as ccrs
    import cartopy.feature as cfeature
    from cartopy.io.shapereader import natural_earth, Reader

    country_counts = (
        df[df["country"] != "Unknown"]["country"]
        .value_counts()
        .rename(index=fix_country_name)
    )
    # Merge duplicates after rename (e.g., if two names map to same NE name)
    country_counts = country_counts.groupby(level=0).sum()

    max_count = country_counts.max()
    cmap = plt.cm.YlOrRd
    norm = mcolors.LogNorm(vmin=1, vmax=max_count)

    shp_path = natural_earth(resolution="110m", category="cultural",
                              name="admin_0_countries")

    ax_map = ax.figure.add_axes(
        ax.get_position(),
        projection=ccrs.Robinson(),
        label="cartopy_map"
    )
    ax.set_visible(False)

    ax_map.set_global()
    ax_map.add_feature(cfeature.OCEAN, facecolor="#D6EAF8", zorder=0)
    ax_map.add_feature(cfeature.LAND,  facecolor="#F0F0F0", zorder=1)
    ax_map.add_feature(cfeature.BORDERS, linewidth=0.3, edgecolor="#AAAAAA", zorder=3)
    ax_map.add_feature(cfeature.COASTLINE, linewidth=0.4, edgecolor="#888888", zorder=3)

    reader = Reader(shp_path)
    for record in reader.records():
        name = record.attributes.get("NAME", "") or record.attributes.get("NAME_LONG", "")
        count = country_counts.get(name, 0)
        if count > 0:
            color = cmap(norm(count))
        else:
            color = "#E8E8E8"
        ax_map.add_geometries(
            [record.geometry], ccrs.PlateCarree(),
            facecolor=color, edgecolor="#AAAAAA", linewidth=0.3, zorder=2
        )

    # Colorbar
    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = plt.colorbar(sm, ax=ax_map, orientation="horizontal",
                        fraction=0.035, pad=0.04, shrink=0.55)
    cbar.set_label("Number of postings (log scale)", fontsize=8)
    cbar.ax.tick_params(labelsize=7)

    ax_map.set_title(
        f"A  Global Distribution of Postdoctoral Job Postings  (N = {len(df):,})",
        fontsize=10, fontweight="bold", pad=8
    )


# ══════════════════════════════════════════════════════════════════════════════
# 5. Figure 2: Conditions, Patterns & Diagnostics
# ══════════════════════════════════════════════════════════════════════════════

def make_figure2(df: pd.DataFrame) -> None:
    print("[fig2] building …")

    # ── precompute ─────────────────────────────────────────────────────────────
    region_order = ["Europe","North America","Asia","Oceania","Latin America","Africa","Middle East"]
    df_known = df[df["continent_region"] != "Unknown"].copy()

    # Theme × region heatmap
    theme_map = {
        "tm_theme_life_sciences":               "Life Sciences",
        "tm_theme_health_medicine":             "Health & Medicine",
        "tm_theme_physical_sciences":           "Physical Sciences",
        "tm_theme_engineering":                 "Engineering",
        "tm_theme_computer_science_ai":         "CS & AI",
        "tm_theme_ecology_environment_climate": "Ecology & Environment",
        "tm_theme_social_sciences":             "Social Sciences",
        "tm_theme_economics":                   "Economics",
    }
    theme_cols_present = {col: lbl for col, lbl in theme_map.items() if col in df.columns}

    # Build theme × region matrix (% of postings in region with this theme)
    hmap_data = {}
    for col, lbl in theme_cols_present.items():
        row = {}
        for reg in region_order:
            sub = df_known[df_known["continent_region"] == reg]
            row[reg] = 100 * sub[col].sum() / max(len(sub), 1) if len(sub) > 0 else 0
        hmap_data[lbl] = row
    hmap_df = pd.DataFrame(hmap_data).T  # themes × regions
    hmap_df = hmap_df[region_order]

    # Top 15 countries (excluding Unknown)
    top_countries = (
        df[df["country"] != "Unknown"]["country"]
        .value_counts().head(15)
    )

    # Salary transparency by source
    source_labels = {
        "linkedin_jobs":              "LinkedIn",
        "jobs_ac_uk":                 "jobs.ac.uk",
        "the_unijobs":                "THE Unijobs",
        "nature_careers_playwright":  "Nature Careers",
        "euraxess":                   "EURAXESS",
        "science_careers":            "Science Careers",
        "euro_science_jobs":          "EuroScience Jobs",
    }
    sal_by_src = (
        df.groupby("source")["salary_numeric"]
        .apply(lambda x: 100 * x.mean())
        .rename(index=source_labels)
        .sort_values(ascending=True)
    )

    # Data completeness by source (key fields)
    completeness_fields = ["title","institution","country","salary_listed","full_text","year"]
    comp_data = {}
    for src, grp in df.groupby("source"):
        lbl = source_labels.get(src, src)
        comp_data[lbl] = {}
        for f in completeness_fields:
            if f == "salary_listed":
                comp_data[lbl][f] = 100 * grp["salary_listed"].mean()
            elif f in grp.columns:
                comp_data[lbl][f] = 100 * grp[f].notna().mean()
            else:
                comp_data[lbl][f] = 0
    comp_df = pd.DataFrame(comp_data).T  # sources × fields

    # Year distribution
    year_src = df.dropna(subset=["year"]).copy()
    year_src["year"] = year_src["year"].astype(int)

    # ── layout ─────────────────────────────────────────────────────────────────
    fig, axes = plt.subplots(3, 2, figsize=(16, 15))
    fig.subplots_adjust(hspace=0.48, wspace=0.38)
    (ax_cnt, ax_year), (ax_hmap, ax_sal_src), (ax_comp, ax_inst) = axes

    # ── Panel A: Top 15 countries ──────────────────────────────────────────────
    c_names = top_countries.index.tolist()
    c_vals  = top_countries.values.tolist()

    # colour by region
    c_to_reg = df.drop_duplicates("country").set_index("country")["continent_region"].to_dict()
    c_colors = [REGION_PALETTE.get(c_to_reg.get(c, "Unknown"), "#999") for c in c_names]
    bars = ax_cnt.barh(c_names, c_vals, color=c_colors, edgecolor="white", linewidth=0.5)
    ax_cnt.set_xlabel("Number of postings")
    ax_cnt.set_title("A  Top 15 Countries by Posting Volume")
    ax_cnt.invert_yaxis()
    for bar, v in zip(bars, c_vals):
        ax_cnt.text(v + 15, bar.get_y() + bar.get_height()/2,
                    f"{v:,}", va="center", fontsize=7.5)
    ax_cnt.set_xlim(0, max(c_vals) * 1.18)
    # legend for region colours
    seen = {}
    for c, col in zip(c_names, c_colors):
        reg = c_to_reg.get(c, "Unknown")
        if reg not in seen:
            seen[reg] = col
    legend_patches = [mpatches.Patch(color=col, label=reg) for reg, col in seen.items()]
    ax_cnt.legend(handles=legend_patches, fontsize=7, loc="lower right",
                  framealpha=0.8, ncol=1)

    # ── Panel B: Year trend ────────────────────────────────────────────────────
    if len(year_src) > 0:
        year_counts = year_src.groupby(["year","source"]).size().unstack(fill_value=0)
        year_counts = year_counts.rename(columns=source_labels)
        year_counts.plot(kind="bar", ax=ax_year, stacked=True,
                         color=[SOURCE_PALETTE.get(
                             {v:k for k,v in source_labels.items()}.get(c,c), "#999")
                             for c in year_counts.columns],
                         edgecolor="white", linewidth=0.5, legend=True)
        ax_year.set_xlabel("Scrape year")
        ax_year.set_ylabel("Number of postings")
        ax_year.set_title("B  Year Distribution of Postings")
        ax_year.tick_params(axis="x", rotation=0)
        ax_year.legend(fontsize=7, loc="upper left", ncol=2, framealpha=0.8)
    else:
        ax_year.text(0.5, 0.5, "Year data unavailable",
                     ha="center", va="center", transform=ax_year.transAxes)
        ax_year.set_title("B  Year Distribution of Postings")

    # ── Panel C: Theme × Region heatmap ───────────────────────────────────────
    if not hmap_df.empty:
        sns.heatmap(
            hmap_df, ax=ax_hmap,
            cmap="YlOrRd", annot=True, fmt=".0f",
            cbar_kws={"label": "% postings", "shrink": 0.8},
            linewidths=0.5, linecolor="white",
            annot_kws={"size": 7.5},
        )
        ax_hmap.set_title("C  Research Theme × Region (% of postings)")
        ax_hmap.set_xlabel("")
        ax_hmap.set_ylabel("")
        ax_hmap.tick_params(axis="x", rotation=30, labelsize=7.5)
        ax_hmap.tick_params(axis="y", labelsize=7.5)
        # Note: % based only on records with full_text (text-mining coverage)
        n_tm = df["tm_theme_life_sciences"].notna().sum()
        ax_hmap.text(0.01, -0.12, f"Note: theme tags from {n_tm:,}/{len(df):,} records with text",
                     transform=ax_hmap.transAxes, fontsize=7, color="#666")

    # ── Panel D: Salary transparency by source ─────────────────────────────────
    src_cols = [SOURCE_PALETTE.get(
        {v:k for k,v in source_labels.items()}.get(n, n), "#999")
        for n in sal_by_src.index]
    bars4 = ax_sal_src.barh(sal_by_src.index, sal_by_src.values,
                              color=src_cols, edgecolor="white", linewidth=0.5)
    ax_sal_src.set_xlabel("% listings with numeric salary range")
    ax_sal_src.set_title("D  Salary Transparency by Source\n(numeric range only)")
    ax_sal_src.set_xlim(0, 110)
    for bar, pct in zip(bars4, sal_by_src.values):
        ax_sal_src.text(pct + 1, bar.get_y() + bar.get_height()/2,
                        f"{pct:.0f}%", va="center", fontsize=8)
    # Annotate sample sizes
    src_n = df.groupby("source").size().rename(index=source_labels)
    for i, name in enumerate(sal_by_src.index):
        n = src_n.get(name, 0)
        ax_sal_src.text(sal_by_src.values[i] + 1,
                        i - 0.35, f"n={n:,}", fontsize=6.5, color="#555", va="top")

    # ── Panel E: Data completeness heatmap ────────────────────────────────────
    field_labels = {
        "title": "Title", "institution": "Institution",
        "country": "Country", "salary_listed": "Salary listed",
        "full_text": "Full text", "year": "Year"
    }
    comp_plot = comp_df.rename(columns=field_labels)
    sns.heatmap(
        comp_plot, ax=ax_comp,
        cmap="RdYlGn", vmin=0, vmax=100,
        annot=True, fmt=".0f",
        cbar_kws={"label": "% complete", "shrink": 0.8},
        linewidths=0.5, linecolor="white",
        annot_kws={"size": 8},
    )
    ax_comp.set_title("E  Data Completeness by Source (%)")
    ax_comp.set_xlabel("")
    ax_comp.set_ylabel("")
    ax_comp.tick_params(axis="x", rotation=20, labelsize=8)
    ax_comp.tick_params(axis="y", labelsize=8)

    # ── Panel F: Top 20 institutions ──────────────────────────────────────────
    # Exclude known job-board names that scrapers may pick up as institutions
    _EXCLUDE_INST = {"Inside Higher Ed", "Academic Positions", "EuroScience Jobs",
                     "jobs.ac.uk", "LinkedIn", "Indeed", "Glassdoor", "ResearchGate"}
    top_inst = (
        df[~df["institution"].isin(_EXCLUDE_INST)]["institution"]
        .value_counts().head(20)
    )
    # colour by first region
    inst_to_reg = (
        df.drop_duplicates("institution")
        .set_index("institution")["continent_region"].to_dict()
    )
    inst_colors = [REGION_PALETTE.get(inst_to_reg.get(name, "Unknown"), "#999")
                   for name in top_inst.index]

    ax_inst.barh(
        [textwrap.shorten(n, width=32, placeholder="…") for n in top_inst.index],
        top_inst.values,
        color=inst_colors, edgecolor="white", linewidth=0.5
    )
    ax_inst.set_xlabel("Number of postings")
    ax_inst.set_title("F  Top 20 Institutions by Posting Volume")
    ax_inst.invert_yaxis()
    ax_inst.tick_params(axis="y", labelsize=7)
    for i, v in enumerate(top_inst.values):
        ax_inst.text(v + 1, i, f"{v:,}", va="center", fontsize=7)
    ax_inst.set_xlim(0, top_inst.max() * 1.18)

    # ── legend for region colours (shared) ────────────────────────────────────
    legend_patches = [mpatches.Patch(color=col, label=reg)
                      for reg, col in REGION_PALETTE.items() if reg != "Unknown"]
    fig.legend(handles=legend_patches, title="Region", fontsize=7.5,
               title_fontsize=8, loc="lower center", ncol=4,
               bbox_to_anchor=(0.5, -0.01), framealpha=0.9)

    fig.suptitle(
        "Global Postdoctoral Job Market — Conditions, Patterns & Data Diagnostics",
        fontsize=12, fontweight="bold", y=1.005
    )

    _save_figure(fig, "figure2_real_data")
    print("[fig2] done")


# ══════════════════════════════════════════════════════════════════════════════
# 6. Data summary markdown
# ══════════════════════════════════════════════════════════════════════════════

def write_summary(df: pd.DataFrame) -> None:
    region_order = ["Europe","North America","Asia","Oceania","Latin America","Africa","Middle East","Unknown"]
    region_counts = df["continent_region"].value_counts().reindex(region_order, fill_value=0)

    source_labels = {
        "linkedin_jobs":              "LinkedIn",
        "jobs_ac_uk":                 "jobs.ac.uk",
        "the_unijobs":                "THE Unijobs",
        "nature_careers_playwright":  "Nature Careers",
        "euraxess":                   "EURAXESS",
        "science_careers":            "Science Careers",
        "euro_science_jobs":          "EuroScience Jobs",
    }

    top_countries = (
        df[df["country"] != "Unknown"]["country"]
        .value_counts().head(10)
    )

    theme_map = {
        "tm_theme_life_sciences":               "Life Sciences",
        "tm_theme_health_medicine":             "Health & Medicine",
        "tm_theme_physical_sciences":           "Physical Sciences",
        "tm_theme_engineering":                 "Engineering",
        "tm_theme_computer_science_ai":         "CS & AI",
        "tm_theme_ecology_environment_climate": "Ecology & Environment",
        "tm_theme_social_sciences":             "Social Sciences",
        "tm_theme_economics":                   "Economics",
    }
    theme_counts = {
        lbl: int(df[col].sum()) for col, lbl in theme_map.items() if col in df.columns
    }
    theme_counts = dict(sorted(theme_counts.items(), key=lambda x: -x[1]))

    lines = [
        "# Postdoctoral Job Market — Real Data Summary",
        f"*Generated from {MASTER_OUT.name}*\n",
        "## Dataset",
        f"| Field | Value |",
        f"|---|---|",
        f"| Total records | {len(df):,} |",
        f"| Sources | {df['source'].nunique()} |",
        f"| Countries | {df['country'].nunique()} |",
        f"| Salary transparency (numeric) | {df['salary_numeric'].mean()*100:.1f}% |",
        f"| Year coverage | {df['year'].notna().mean()*100:.1f}% |",
        "",
        "## Records by Source",
        "| Source | Records | % |",
        "|---|---|---|",
    ]
    total = len(df)
    for src, grp in df.groupby("source"):
        lbl = source_labels.get(src, src)
        lines.append(f"| {lbl} | {len(grp):,} | {100*len(grp)/total:.1f}% |")

    lines += [
        "",
        "## Records by Region",
        "| Region | Records | % |",
        "|---|---|---|",
    ]
    for reg in region_order:
        n = region_counts[reg]
        lines.append(f"| {reg} | {n:,} | {100*n/total:.1f}% |")

    lines += [
        "",
        "## Top 10 Countries",
        "| Country | Records |",
        "|---|---|",
    ]
    for country, n in top_countries.items():
        lines.append(f"| {country} | {n:,} |")

    lines += [
        "",
        "## Research Theme Distribution",
        "*(from text-mining of full_text; multi-label)*",
        "",
        "| Theme | Postings with tag |",
        "|---|---|",
    ]
    for lbl, n in theme_counts.items():
        lines.append(f"| {lbl} | {n:,} |")

    n_tm = df["tm_theme_life_sciences"].notna().sum() if "tm_theme_life_sciences" in df.columns else 0
    lines += [
        "",
        f"*Theme tags available for {n_tm:,} of {total:,} records "
        f"({100*n_tm/total:.0f}% — requires full_text)*",
        "",
        "## Field Completeness",
        "| Field | % Complete |",
        "|---|---|",
    ]
    key_fields = ["title","institution","country","continent_region",
                  "salary_listed","full_text","year"]
    for f in key_fields:
        if f == "salary_listed":
            pct = 100.0  # normalised boolean, always present
        elif f in df.columns:
            pct = 100 * df[f].notna().mean()
        else:
            pct = 0
        lines.append(f"| {f} | {pct:.1f}% |")

    SUMMARY_OUT.write_text("\n".join(lines) + "\n")
    print(f"[summary] saved → {SUMMARY_OUT}")


# ══════════════════════════════════════════════════════════════════════════════
# helpers
# ══════════════════════════════════════════════════════════════════════════════

def _save_figure(fig, name: str) -> None:
    for ext in ("png", "pdf"):
        path = FIG_DIR / f"{name}.{ext}"
        fig.savefig(path, dpi=150, bbox_inches="tight")
        print(f"  saved → {path}")
    plt.close(fig)


# ══════════════════════════════════════════════════════════════════════════════
# main
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    df = build_real_dataset()
    print_summary(df)
    make_figure1(df)
    make_figure2(df)
    write_summary(df)
    print("\n[done] all outputs written.")
