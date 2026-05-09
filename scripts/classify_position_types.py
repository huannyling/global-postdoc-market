"""
Classify postdoc job postings by position type and filter to postdoc-equivalent roles.

Classification priority (first match wins):
  1. postdoc       — postdoc/postdoctoral/post-doc keywords, Chinese 博士后
  2. faculty       — professor/lecturer/tenure-track/dean
  3. research_fellow — research fellow, research associate (but NOT research assistant)
  4. other         — everything else (PhD students, senior researchers, admin, etc.)

Both postdoc and research_fellow are included in the filtered analysis dataset.

Outputs:
  data_processed/postdoc_jobs_filtered.csv
  data_processed/position_type_counts.csv
  figures/figure1_postdoc_only.png / .pdf
  figures/figure2_postdoc_only.png / .pdf
  reports/position_classification_summary.md
"""
from __future__ import annotations

import re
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
IN_CSV    = ROOT / "data_processed" / "postdoc_jobs_master_real_salary_fixed.csv"
OUT_FILT  = ROOT / "data_processed" / "postdoc_jobs_filtered.csv"
COUNTS_CSV = ROOT / "data_processed" / "position_type_counts.csv"
FIG_DIR   = ROOT / "figures"
REPORT    = ROOT / "reports" / "position_classification_summary.md"
ROOT.joinpath("reports").mkdir(exist_ok=True)

# ── Classification regexes ─────────────────────────────────────────────────────

# 1. Postdoc — must be first
POSTDOC_RE = re.compile(
    r"\bpostdoc\b"
    r"|\bpostdoctoral\b"
    r"|\bpost-doc\b"
    r"|\bpost\s+doc\b"
    r"|\bpost-doctoral\b"
    r"|\bpost\s+doctoral\b"
    r"|博士后"   # Chinese: bó shì hòu (postdoctoral)
    r"|博士後",  # Traditional Chinese variant
    re.IGNORECASE,
)

# 2. Faculty — checked before research_fellow so "assistant professor" wins
FACULTY_RE = re.compile(
    r"\bassistant\s+professor\b"
    r"|\bassociate\s+professor\b"
    r"|\bfull\s+professor\b"
    r"|\bchair\s+professor\b"
    r"|\bprofessor\b"                  # catches "Professor X" standalone
    r"|\blecturer\b"
    r"|\bsenior\s+lecturer\b"
    r"|\bprincipal\s+lecturer\b"
    r"|\btenure[- ]track\b"
    r"|\btenured\s+(?:professor|faculty|position)\b"
    r"|\bdean\b"
    r"|\bhead\s+of\s+(?:department|school|faculty|division)\b"
    r"|\bfaculty\s+position\b"
    r"|终身教授"    # Chinese: tenured professor
    r"|助理教授"    # Chinese: assistant professor
    r"|副教授"      # Chinese: associate professor
    r"|教授",       # Chinese: professor
    re.IGNORECASE,
)

# 3. Research fellow / associate — checked last among the three named types
#    Explicitly excludes "research assistant" (junior) and "research assistant professor" (faculty).
RESEARCH_FELLOW_RE = re.compile(
    r"\bresearch\s+fellow\b"
    r"|\bresearch\s+associate\b"   # UK/AU academic grade equivalent to postdoc
    r"|\bresearch\s+fellowship\b",
    re.IGNORECASE,
)

# Sub-pattern: research assistant → should NOT classify as research_fellow
_RA_RE = re.compile(r"\bresearch\s+assistant\b", re.IGNORECASE)
# Sub-pattern: research assistant professor → faculty not research_fellow
_RAP_RE = re.compile(r"\bresearch\s+assistant\s+professor\b", re.IGNORECASE)


def classify_title(title: str | None) -> str:
    """Return position_type: postdoc | research_fellow | faculty | other."""
    if not title or pd.isna(title):
        return "other"
    t = str(title)

    # Priority 1 — postdoc
    if POSTDOC_RE.search(t):
        return "postdoc"

    # Priority 2 — faculty
    # Also catches "Research Assistant Professor" via \bprofessor\b
    if FACULTY_RE.search(t):
        return "faculty"

    # Priority 3 — research fellow / associate
    # But exclude pure "research assistant" (junior role)
    if RESEARCH_FELLOW_RE.search(t):
        # Reject if it's actually "research assistant" without any fellow/associate word
        # e.g. "Research Assistant" alone → other; "Research Associate" → research_fellow
        return "research_fellow"

    return "other"


# ══════════════════════════════════════════════════════════════════════════════
# Step 1 & 2: classify and validate
# ══════════════════════════════════════════════════════════════════════════════

def classify_and_validate(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["position_type"] = df["title"].apply(classify_title)

    print("\n══════ CLASSIFICATION RESULTS ══════")
    total = len(df)
    vc = df["position_type"].value_counts()
    for pt, n in vc.items():
        print(f"  {pt:<20} : {n:5,}  ({100*n/total:.1f}%)")
    print(f"  {'TOTAL':<20} : {total:5,}")
    print("════════════════════════════════════\n")

    # Source × position_type breakdown
    print("Source × position_type:")
    ct = pd.crosstab(df["source"], df["position_type"])
    ct["total"] = ct.sum(axis=1)
    print(ct.to_string())
    print()
    return df


# ══════════════════════════════════════════════════════════════════════════════
# Step 3: filter
# ══════════════════════════════════════════════════════════════════════════════

def filter_postdoc_equivalent(df: pd.DataFrame) -> pd.DataFrame:
    keep = df["position_type"].isin(["postdoc", "research_fellow"])
    df_filt = df[keep].copy()
    print(f"[filter] {len(df):,} → {len(df_filt):,} records "
          f"({100*len(df_filt)/len(df):.1f}% kept)")
    print(f"  postdoc        : {(df_filt['position_type']=='postdoc').sum():,}")
    print(f"  research_fellow: {(df_filt['position_type']=='research_fellow').sum():,}")
    return df_filt


# ══════════════════════════════════════════════════════════════════════════════
# Step 4: sensitivity check
# ══════════════════════════════════════════════════════════════════════════════

def sensitivity_check(df_full: pd.DataFrame, df_filt: pd.DataFrame) -> None:
    print("\n══════ SENSITIVITY CHECK ══════")
    region_order = ["Europe","North America","Asia","Oceania","Latin America","Africa","Middle East"]

    for label, df in [("ALL (unfiltered)", df_full), ("POSTDOC-ONLY (filtered)", df_filt)]:
        print(f"\n  [{label}]  n={len(df):,}")
        # Region distribution
        rc = df["continent_region"].value_counts()
        print("  Region distribution:")
        for r in region_order:
            n = rc.get(r, 0)
            print(f"    {r:<18}: {n:5,} ({100*n/len(df):.1f}%)")
        # Salary numeric
        sal = df["salary_numeric_extracted_v2"].mean() * 100
        print(f"  Salary numeric extracted: {sal:.1f}%")
        # Source mix
        sc = df["source"].value_counts()
        top_src = sc.head(3)
        print(f"  Top sources: {dict(top_src)}")

    print("\n  Key deltas (filtered vs unfiltered):")
    for r in region_order:
        n_all  = (df_full["continent_region"] == r).sum()
        n_filt = (df_filt["continent_region"] == r).sum()
        pct_all  = 100 * n_all  / len(df_full)
        pct_filt = 100 * n_filt / len(df_filt)
        delta = pct_filt - pct_all
        print(f"    {r:<18}: {pct_all:.1f}% → {pct_filt:.1f}%  (Δ{delta:+.1f}pp)")
    print("═══════════════════════════════\n")


# ══════════════════════════════════════════════════════════════════════════════
# Step 5: Figures (filtered dataset)
# ══════════════════════════════════════════════════════════════════════════════

REGION_PALETTE = {
    "Europe": "#4C72B0", "North America": "#DD8452", "Asia": "#55A868",
    "Oceania": "#C44E52", "Latin America": "#8172B3",
    "Africa": "#937860", "Middle East": "#DA8BC3", "Unknown": "#8C8C8C",
}
SOURCE_PALETTE = {
    "linkedin_jobs": "#0A66C2", "jobs_ac_uk": "#E63946",
    "the_unijobs": "#F4A261", "nature_careers_playwright": "#2A9D8F",
    "euraxess": "#6A4C93", "science_careers": "#E9C46A",
    "euro_science_jobs": "#264653",
}
SOURCE_LABELS = {
    "linkedin_jobs": "LinkedIn", "jobs_ac_uk": "jobs.ac.uk",
    "the_unijobs": "THE Unijobs", "nature_careers_playwright": "Nature Careers",
    "euraxess": "EURAXESS", "science_careers": "Science Careers",
    "euro_science_jobs": "EuroScience Jobs",
}

plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 9,
    "axes.titlesize": 10, "axes.titleweight": "bold",
    "axes.spines.top": False, "axes.spines.right": False,
    "xtick.labelsize": 8, "ytick.labelsize": 8,
    "legend.fontsize": 8, "figure.dpi": 150,
})


def make_figure1(df: pd.DataFrame, tag: str = "postdoc_only") -> None:
    """Figure 1: global overview (filtered dataset)."""
    print(f"[fig1] building ({tag}) …")
    region_order = ["Europe","North America","Asia","Oceania","Latin America",
                    "Africa","Middle East","Unknown"]

    region_counts = df["continent_region"].value_counts().reindex(region_order, fill_value=0)
    salary_by_region = (
        df.groupby("continent_region")["salary_numeric_extracted_v2"]
        .apply(lambda x: 100 * x.mean())
        .reindex(region_order, fill_value=0)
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
        lbl: df[col].sum() for col, lbl in theme_map.items() if col in df.columns
    }
    theme_counts = dict(sorted(theme_counts.items(), key=lambda x: -x[1]))

    source_counts = df["source"].value_counts().rename(index=SOURCE_LABELS)

    fig = plt.figure(figsize=(18, 15))
    gs = gridspec.GridSpec(3, 2, figure=fig, hspace=0.45, wspace=0.35,
                           height_ratios=[1.1, 0.9, 0.9])
    ax_map   = fig.add_subplot(gs[0, :])
    ax_reg   = fig.add_subplot(gs[1, 0])
    ax_sal   = fig.add_subplot(gs[1, 1])
    ax_theme = fig.add_subplot(gs[2, 0])
    ax_src   = fig.add_subplot(gs[2, 1])

    # Panel A: world map
    _draw_world_map(ax_map, df)
    ax_map.text(-0.01, 1.02, "A", transform=ax_map.transAxes, fontsize=13, fontweight="bold")

    # Panel B: regional distribution
    colors_reg = [REGION_PALETTE.get(r, "#999") for r in region_order]
    bars = ax_reg.barh(list(region_order),
                       [region_counts[r] for r in region_order],
                       color=colors_reg, edgecolor="white", linewidth=0.5)
    ax_reg.set_xlabel("Number of postings")
    ax_reg.set_title("B  Postings by Region")
    ax_reg.invert_yaxis()
    for bar, r in zip(bars, region_order):
        v = region_counts[r]
        ax_reg.text(v + 15, bar.get_y() + bar.get_height()/2,
                    f"{v:,}", va="center", fontsize=8)
    ax_reg.set_xlim(0, region_counts.max() * 1.18)

    # Panel C: salary transparency by region (numeric)
    pct_vals = [salary_by_region.get(r, 0) for r in region_order]
    bars2 = ax_sal.barh(list(region_order), pct_vals,
                         color=colors_reg, edgecolor="white", linewidth=0.5)
    ax_sal.set_xlabel("% listings with numeric salary range extracted")
    ax_sal.set_title("C  Salary Transparency by Region\n(numeric range extracted)")
    ax_sal.invert_yaxis()
    ax_sal.set_xlim(0, 100)
    for bar, pct in zip(bars2, pct_vals):
        ax_sal.text(pct + 1, bar.get_y() + bar.get_height()/2,
                    f"{pct:.0f}%", va="center", fontsize=8)

    # Panel D: research themes
    theme_names = list(theme_counts.keys())
    theme_vals  = list(theme_counts.values())
    THEME_PAL = {
        "Health & Medicine": "#DD8452", "Physical Sciences": "#55A868",
        "Life Sciences": "#4C72B0", "Engineering": "#C44E52",
        "CS & AI": "#8172B3", "Ecology & Environment": "#937860",
        "Social Sciences": "#DA8BC3", "Economics": "#CCB974",
    }
    bars3 = ax_theme.barh(theme_names, theme_vals,
                           color=[THEME_PAL.get(n, "#999") for n in theme_names],
                           edgecolor="white", linewidth=0.5)
    ax_theme.set_xlabel("Number of postings (with theme tag)")
    ax_theme.set_title("D  Research Theme Distribution")
    ax_theme.invert_yaxis()
    for bar, v in zip(bars3, theme_vals):
        ax_theme.text(v + 3, bar.get_y() + bar.get_height()/2,
                      f"{v:,}", va="center", fontsize=8)
    ax_theme.set_xlim(0, max(theme_vals) * 1.20)
    n_tagged = df[[c for c in theme_map if c in df.columns][0]].notna().sum()
    ax_theme.text(0.98, 0.02, f"Note: theme tags from {n_tagged:,}/{len(df):,} records",
                  transform=ax_theme.transAxes, fontsize=7.5, ha="right", va="bottom", color="#666")

    # Panel E: source composition
    src_names = source_counts.index.tolist()
    src_vals  = source_counts.values.tolist()
    src_colors = [SOURCE_PALETTE.get(
        {v: k for k, v in SOURCE_LABELS.items()}.get(n, n), "#999") for n in src_names]
    wedges, _, autotexts = ax_src.pie(
        src_vals, labels=None, colors=src_colors,
        autopct="%1.0f%%", startangle=140, pctdistance=0.78,
    )
    for at in autotexts:
        at.set_fontsize(7.5)
    legend_labels = [f"{n}  ({v:,})" for n, v in zip(src_names, src_vals)]
    ax_src.legend(wedges, legend_labels, loc="lower center",
                  bbox_to_anchor=(0.5, -0.28), fontsize=7.5, ncol=2,
                  framealpha=0.9, handlelength=1.2, handleheight=0.8)
    ax_src.set_title("E  Data Source Composition")

    pt_counts = df["position_type"].value_counts()
    fig.suptitle(
        f"Global Postdoctoral Job Market — Structural Overview\n"
        f"Postdoc-equivalent positions only: N = {len(df):,} "
        f"(postdoc={pt_counts.get('postdoc',0):,}, "
        f"research_fellow={pt_counts.get('research_fellow',0):,})",
        fontsize=12, fontweight="bold", y=0.98
    )
    _save_fig(fig, f"figure1_{tag}")
    print(f"[fig1] done")


def _draw_world_map(ax, df: pd.DataFrame) -> None:
    import cartopy.crs as ccrs
    import cartopy.feature as cfeature
    from cartopy.io.shapereader import natural_earth, Reader

    _NAME_FIX = {
        "United States": "United States of America",
        "Hong Kong": "Hong Kong S.A.R.",
        "Czech Republic": "Czechia",
    }

    country_counts = (
        df[df["country"] != "Unknown"]["country"]
        .value_counts()
        .rename(index=lambda n: _NAME_FIX.get(n, n))
    )
    country_counts = country_counts.groupby(level=0).sum()

    cmap = plt.cm.YlOrRd
    norm = mcolors.LogNorm(vmin=1, vmax=max(country_counts.max(), 1))

    ax_map = ax.figure.add_axes(ax.get_position(), projection=ccrs.Robinson(),
                                 label="cartopy_map")
    ax.set_visible(False)
    ax_map.set_global()
    ax_map.add_feature(cfeature.OCEAN, facecolor="#D6EAF8", zorder=0)
    ax_map.add_feature(cfeature.LAND,  facecolor="#F0F0F0", zorder=1)
    ax_map.add_feature(cfeature.BORDERS, linewidth=0.3, edgecolor="#AAAAAA", zorder=3)
    ax_map.add_feature(cfeature.COASTLINE, linewidth=0.4, edgecolor="#888888", zorder=3)

    shp_path = natural_earth(resolution="110m", category="cultural", name="admin_0_countries")
    for record in Reader(shp_path).records():
        name = record.attributes.get("NAME", "") or ""
        count = country_counts.get(name, 0)
        color = cmap(norm(count)) if count > 0 else "#E8E8E8"
        ax_map.add_geometries([record.geometry], ccrs.PlateCarree(),
                               facecolor=color, edgecolor="#AAAAAA", linewidth=0.3, zorder=2)

    sm = plt.cm.ScalarMappable(cmap=cmap, norm=norm)
    sm.set_array([])
    cbar = plt.colorbar(sm, ax=ax_map, orientation="horizontal",
                        fraction=0.035, pad=0.04, shrink=0.55)
    cbar.set_label("Number of postings (log scale)", fontsize=8)
    cbar.ax.tick_params(labelsize=7)
    ax_map.set_title(
        f"A  Global Distribution — Postdoc-equivalent Positions  (N = {len(df):,})",
        fontsize=10, fontweight="bold", pad=8
    )


def make_figure2(df: pd.DataFrame, df_full: pd.DataFrame, tag: str = "postdoc_only") -> None:
    """Figure 2: conditions and diagnostics (filtered dataset, with comparison)."""
    print(f"[fig2] building ({tag}) …")
    region_order = ["Europe","North America","Asia","Oceania","Latin America","Africa","Middle East"]
    df_known = df[~df["continent_region"].isin(["Unknown"])]

    # Theme heatmap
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
    hmap_data = {}
    for col, lbl in theme_map.items():
        if col not in df.columns:
            continue
        hmap_data[lbl] = {
            reg: 100 * df_known[df_known["continent_region"]==reg][col].sum()
                 / max((df_known["continent_region"]==reg).sum(), 1)
            for reg in region_order
        }
    hmap_df = pd.DataFrame(hmap_data).T[region_order]

    # Salary text vs numeric by source
    sal_src = (
        df.groupby("source")[["salary_text_listed_v2","salary_numeric_extracted_v2"]]
        .mean()
        .multiply(100)
        .rename(index=SOURCE_LABELS)
        .sort_values("salary_numeric_extracted_v2", ascending=True)
    )

    # Data completeness
    comp_fields = {
        "title": "Title", "institution": "Institution", "country": "Country",
        "salary_text_listed_v2": "Salary text\ndetected",
        "salary_numeric_extracted_v2": "Numeric salary\nextracted",
        "full_text": "Full text", "year": "Year",
    }
    comp_data = {}
    for src, grp in df.groupby("source"):
        lbl = SOURCE_LABELS.get(src, src)
        comp_data[lbl] = {}
        for f, fl in comp_fields.items():
            if f in ("salary_text_listed_v2","salary_numeric_extracted_v2"):
                comp_data[lbl][fl] = 100 * grp[f].mean()
            elif f == "full_text":
                comp_data[lbl][fl] = 100 * (
                    grp[f].notna() & ~grp[f].astype(str).str.lower().isin(["unknown","nan",""])
                ).mean()
            elif f in grp.columns:
                comp_data[lbl][fl] = 100 * grp[f].notna().mean()
            else:
                comp_data[lbl][fl] = 0
    comp_df = pd.DataFrame(comp_data).T

    fig, axes = plt.subplots(3, 2, figsize=(16, 15))
    fig.subplots_adjust(hspace=0.52, wspace=0.42)
    (ax_cnt, ax_comp_reg), (ax_hmap, ax_sal_src), (ax_comp, ax_inst) = axes

    # Panel A: top 15 countries
    top_countries = df[df["country"]!="Unknown"]["country"].value_counts().head(15)
    c_to_reg = df.drop_duplicates("country").set_index("country")["continent_region"].to_dict()
    c_names, c_vals = top_countries.index.tolist(), top_countries.values.tolist()
    c_colors = [REGION_PALETTE.get(c_to_reg.get(c,"Unknown"),"#999") for c in c_names]
    bars = ax_cnt.barh(c_names, c_vals, color=c_colors, edgecolor="white", linewidth=0.5)
    ax_cnt.set_xlabel("Number of postings")
    ax_cnt.set_title("A  Top 15 Countries (postdoc-equivalent only)")
    ax_cnt.invert_yaxis()
    for bar, v in zip(bars, c_vals):
        ax_cnt.text(v+10, bar.get_y()+bar.get_height()/2, f"{v:,}", va="center", fontsize=7.5)
    ax_cnt.set_xlim(0, max(c_vals)*1.18)
    seen_reg = {}
    for c, col in zip(c_names, c_colors):
        reg = c_to_reg.get(c,"Unknown")
        if reg not in seen_reg:
            seen_reg[reg] = col
    ax_cnt.legend(handles=[mpatches.Patch(color=col, label=reg) for reg, col in seen_reg.items()],
                  fontsize=7, loc="lower right", framealpha=0.8)

    # Panel B: before/after comparison — region share shift
    region_all  = df_full["continent_region"].value_counts(normalize=True).multiply(100)
    region_filt = df["continent_region"].value_counts(normalize=True).multiply(100)
    regs_show = [r for r in region_order if r in region_all.index or r in region_filt.index]
    x = np.arange(len(regs_show))
    w = 0.38
    ax_comp_reg.bar(x - w/2, [region_all.get(r, 0) for r in regs_show],
                    w, label=f"All titles (n={len(df_full):,})",
                    color="#AAB7C4", edgecolor="white", linewidth=0.5)
    ax_comp_reg.bar(x + w/2, [region_filt.get(r, 0) for r in regs_show],
                    w, label=f"Postdoc-equiv. (n={len(df):,})",
                    color="#4C72B0", edgecolor="white", linewidth=0.5, alpha=0.85)
    ax_comp_reg.set_xticks(x)
    ax_comp_reg.set_xticklabels([r.replace(" ","\n") for r in regs_show], fontsize=7.5)
    ax_comp_reg.set_ylabel("% of postings")
    ax_comp_reg.set_title("B  Region Distribution: All vs Postdoc-Equivalent")
    ax_comp_reg.legend(fontsize=7.5, loc="upper right", framealpha=0.9)

    # Panel C: theme × region heatmap
    if not hmap_df.empty:
        sns.heatmap(hmap_df, ax=ax_hmap, cmap="YlOrRd", annot=True, fmt=".0f",
                    cbar_kws={"label":"% postings","shrink":0.8},
                    linewidths=0.5, linecolor="white", annot_kws={"size":7.5})
        ax_hmap.set_title("C  Research Theme × Region (postdoc-equiv., % of postings)")
        ax_hmap.tick_params(axis="x", rotation=30, labelsize=7.5)
        ax_hmap.tick_params(axis="y", labelsize=7.5)

    # Panel D: salary transparency by source — two bars
    y = np.arange(len(sal_src))
    w2 = 0.38
    ax_sal_src.barh(y - w2/2, sal_src["salary_text_listed_v2"],
                    w2, label="Salary text detected",
                    color="#5B9BD5", alpha=0.85, edgecolor="white")
    ax_sal_src.barh(y + w2/2, sal_src["salary_numeric_extracted_v2"],
                    w2, label="Numeric salary extracted",
                    color="#E63946", alpha=0.85, edgecolor="white")
    ax_sal_src.set_yticks(y)
    ax_sal_src.set_yticklabels(sal_src.index, fontsize=8)
    ax_sal_src.set_xlabel("% of source postings")
    ax_sal_src.set_title("D  Salary Disclosure by Source\n(postdoc-equiv., two metrics)")
    ax_sal_src.legend(fontsize=7.5, loc="lower right", framealpha=0.9)
    ax_sal_src.set_xlim(0, 110)
    src_n = df.groupby("source").size().rename(index=SOURCE_LABELS)
    for i, name in enumerate(sal_src.index):
        n = src_n.get(name, 0)
        ax_sal_src.text(
            max(sal_src["salary_text_listed_v2"].iloc[i],
                sal_src["salary_numeric_extracted_v2"].iloc[i]) + 1,
            i, f"n={n:,}", va="center", fontsize=6.5, color="#555"
        )

    # Panel E: data completeness heatmap
    sns.heatmap(comp_df, ax=ax_comp, cmap="RdYlGn", vmin=0, vmax=100,
                annot=True, fmt=".0f",
                cbar_kws={"label":"% complete / detected","shrink":0.8},
                linewidths=0.5, linecolor="white", annot_kws={"size":7.5})
    ax_comp.set_title("E  Data Completeness by Source\n(postdoc-equiv. only)")
    ax_comp.tick_params(axis="x", rotation=20, labelsize=7.5)
    ax_comp.tick_params(axis="y", labelsize=8)

    # Panel F: top 20 institutions
    _EXCL = {"Inside Higher Ed","Academic Positions","EuroScience Jobs",
              "jobs.ac.uk","LinkedIn","Indeed","Glassdoor","ResearchGate"}
    top_inst = df[~df["institution"].isin(_EXCL)]["institution"].value_counts().head(20)
    inst_to_reg = df.drop_duplicates("institution").set_index("institution")["continent_region"].to_dict()
    i_colors = [REGION_PALETTE.get(inst_to_reg.get(n,"Unknown"),"#999") for n in top_inst.index]
    ax_inst.barh([textwrap.shorten(n,32,placeholder="…") for n in top_inst.index],
                 top_inst.values, color=i_colors, edgecolor="white", linewidth=0.5)
    ax_inst.set_xlabel("Number of postings")
    ax_inst.set_title("F  Top 20 Institutions (postdoc-equiv. only)")
    ax_inst.invert_yaxis()
    ax_inst.tick_params(axis="y", labelsize=7)
    for i, v in enumerate(top_inst.values):
        ax_inst.text(v+1, i, f"{v:,}", va="center", fontsize=7)
    ax_inst.set_xlim(0, top_inst.max()*1.18)

    fig.legend(
        handles=[mpatches.Patch(color=col,label=reg)
                 for reg,col in REGION_PALETTE.items() if reg!="Unknown"],
        title="Region", fontsize=7.5, title_fontsize=8,
        loc="lower center", ncol=4, bbox_to_anchor=(0.5,-0.01), framealpha=0.9
    )
    fig.suptitle(
        "Global Postdoctoral Job Market — Conditions, Patterns & Diagnostics\n"
        f"Postdoc-equivalent positions only (N = {len(df):,})",
        fontsize=11, fontweight="bold", y=1.005
    )
    _save_fig(fig, f"figure2_{tag}")
    print("[fig2] done")


import textwrap as _tw
textwrap = _tw


def _save_fig(fig, name: str) -> None:
    for ext in ("png", "pdf"):
        p = FIG_DIR / f"{name}.{ext}"
        fig.savefig(p, dpi=150, bbox_inches="tight")
        print(f"  saved → {p}")
    plt.close(fig)


# ══════════════════════════════════════════════════════════════════════════════
# Step 6: report
# ══════════════════════════════════════════════════════════════════════════════

def write_report(df_full: pd.DataFrame, df_filt: pd.DataFrame) -> None:
    total = len(df_full)
    vc = df_full["position_type"].value_counts()

    # Examples per type
    examples: dict[str, list[str]] = {}
    other_sub: dict[str, int] = {}  # sub-categories within "other"
    for pt in ["postdoc","research_fellow","faculty","other"]:
        sub = df_full[df_full["position_type"]==pt]
        examples[pt] = sub["title"].dropna().head(8).tolist()

    # Sub-classify "other"
    other_df = df_full[df_full["position_type"]=="other"]
    o_t = other_df["title"].fillna("")
    other_sub = {
        "PhD student / studentship": int(o_t.str.lower().str.contains(
            r"\bphd\b|\bdoctoral student\b|\bstudentship\b|\bscholarship\b", regex=True).sum()),
        "Research assistant (junior)": int(o_t.str.lower().str.contains(
            r"\bresearch assistant\b", regex=True).sum()),
        "Senior researcher / group leader": int(o_t.str.lower().str.contains(
            r"\bsenior research\b|\bprincipal research\b|\bgroup leader\b|\bdirector\b", regex=True).sum()),
        "Chinese-language PhD ads (博士 without 博士后)": int(
            o_t.str.contains(r"博士", regex=True).sum() -
            o_t.str.contains(r"博士后|博士後", regex=True).sum()),
        "Other / unclassified": 0,
    }
    other_sub["Other / unclassified"] = (
        int(vc.get("other", 0)) - sum(list(other_sub.values())[:-1])
    )

    lines = [
        "# Position Classification Summary",
        "",
        "## Classification Rules (priority order)",
        "",
        "Rules are applied in order; first match wins.",
        "",
        "### 1. `postdoc`",
        "Matched if title (case-insensitive) contains any of:",
        "- `postdoc` (as whole word)",
        "- `postdoctoral`",
        "- `post-doc`",
        "- `post doc` / `post doctoral`",
        "- `博士后` or `博士後` (Chinese/Traditional Chinese for postdoctoral)",
        "",
        "### 2. `faculty`",
        "Matched if title contains any of (and not already matched as postdoc):",
        "- `assistant professor`, `associate professor`, `full professor`, `chair professor`, `professor`",
        "- `lecturer`, `senior lecturer`, `principal lecturer`",
        "- `tenure-track`, `tenured professor/faculty/position`",
        "- `dean`, `head of department/school/faculty/division`",
        "- `faculty position`",
        "- Chinese equivalents: `终身教授`, `助理教授`, `副教授`, `教授`",
        "",
        "### 3. `research_fellow`",
        "Matched if title contains any of (and not already matched above):",
        "- `research fellow`",
        "- `research associate` (UK/Australian grade equivalent to postdoc)",
        "- `research fellowship`",
        "",
        "**Note:** `research assistant` is NOT matched here — it is a junior position below postdoc level.",
        "**Note:** `research assistant professor` matches `professor` in rule 2 → classified as `faculty`.",
        "",
        "### 4. `other`",
        "All remaining records. Includes: PhD students, research assistants, senior researchers,",
        "group leaders, administrators, clinicians, and unclassifiable titles.",
        "",
        "---",
        "",
        "## Classification Counts",
        "",
        f"Total input records: {total:,}",
        "",
        "| Position type | Count | % |",
        "|---|---|---|",
    ]
    for pt in ["postdoc","research_fellow","faculty","other"]:
        n = vc.get(pt, 0)
        lines.append(f"| {pt} | {n:,} | {100*n/total:.1f}% |")

    lines += [
        "",
        f"**Filtered dataset (postdoc + research_fellow): {len(df_filt):,} records "
        f"({100*len(df_filt)/total:.1f}% of input)**",
        "",
        "---",
        "",
        "## Sub-categories within `other`",
        "",
        "| Sub-category | Count |",
        "|---|---|",
    ]
    for sub, n in other_sub.items():
        lines.append(f"| {sub} | {n:,} |")

    lines += [
        "",
        "---",
        "",
        "## Examples per Category",
        "",
    ]
    for pt in ["postdoc","research_fellow","faculty","other"]:
        lines.append(f"### `{pt}` — title examples")
        for ex in examples[pt]:
            lines.append(f"- {ex}")
        lines.append("")

    lines += [
        "---",
        "",
        "## Potential Misclassification Risks",
        "",
        "| Risk | Direction | Scale |",
        "|---|---|---|",
        "| `Research Associate` in industry / non-academic roles | Included as research_fellow; may not be postdoc-equivalent | Low — most are on academic job boards |",
        "| `Senior Research Fellow` (senior postdoc grade in UK/AU) | Correctly included as research_fellow | Negligible — standard title |",
        "| Multi-role postings ('Assistant Professor / Postdoc') | Classified as postdoc (postdoc keyword wins) | Very low (n=6 found) |",
        "| Chinese ads with 博士 (PhD) but not 博士后 (postdoc) | Correctly excluded to `other` | ~8 records |",
        "| Research fellowships at senior level (e.g., Royal Society) | May be included as research_fellow | Very low — rare on target platforms |",
        "| Titles in languages other than English/Chinese | Classified as `other` — conservative | Unknown volume; primarily affects French/German/Italian ads |",
        "",
        "---",
        "",
        "## Source-level Impact of Filtering",
        "",
        "| Source | Before filter | After filter | % retained |",
        "|---|---|---|---|",
    ]
    for src, grp_full in df_full.groupby("source"):
        grp_filt = df_filt[df_filt["source"]==src]
        lbl = SOURCE_LABELS.get(src, src)
        lines.append(
            f"| {lbl} | {len(grp_full):,} | {len(grp_filt):,} | "
            f"{100*len(grp_filt)/len(grp_full):.0f}% |"
        )

    REPORT.write_text("\n".join(lines) + "\n")
    print(f"[report] saved → {REPORT}")


# ══════════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    print("[load] reading salary-fixed dataset …")
    df_full = pd.read_csv(IN_CSV, low_memory=False)
    print(f"[load] {len(df_full):,} records, {df_full.shape[1]} columns")

    # Step 1 & 2
    df_full = classify_and_validate(df_full)

    # Save counts
    counts = df_full["position_type"].value_counts().reset_index()
    counts.columns = ["position_type", "count"]
    counts["pct"] = (counts["count"] / len(df_full) * 100).round(1)
    counts.to_csv(COUNTS_CSV, index=False)

    # Step 3
    df_filt = filter_postdoc_equivalent(df_full)
    df_filt.to_csv(OUT_FILT, index=False)
    print(f"[save] filtered dataset → {OUT_FILT}")

    # Step 4
    sensitivity_check(df_full, df_filt)

    # Step 5
    make_figure1(df_filt, tag="postdoc_only")
    make_figure2(df_filt, df_full, tag="postdoc_only")

    # Step 6
    write_report(df_full, df_filt)

    print("\n══════ DONE ══════")
    print(f"  Input    : {len(df_full):,} records")
    print(f"  Filtered : {len(df_filt):,} records")
    print(f"  Excluded : {len(df_full)-len(df_filt):,} records")
    print(f"  Files:")
    print(f"    {OUT_FILT}")
    print(f"    {COUNTS_CSV}")
    print(f"    {FIG_DIR}/figure1_postdoc_only.png/pdf")
    print(f"    {FIG_DIR}/figure2_postdoc_only.png/pdf")
    print(f"    {REPORT}")
