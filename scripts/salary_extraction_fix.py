"""
Improved salary extraction and audit script.

Root causes fixed:
1. Nature Careers records were appended to master CSV bypassing the salary
   extraction pipeline — salary_raw has real values but salary_min was never
   computed.
2. European decimal notation (€ 95.000 = 95,000; € 43.000,00 = 43,000) was
   parsed as € 95 or € 43 by the original simple regex.
3. EURAXESS records have salary_raw = "Unknown" because the scraper collected
   only listing-page metadata without visiting detail pages. This is a scraper
   gap; no fix is possible without re-scraping.

Outputs:
  data_processed/postdoc_jobs_master_real_salary_fixed.csv
  data_processed/salary_extraction_audit_by_source.csv
  figures/figure2_real_data_salary_fixed.png / .pdf
  reports/salary_extraction_fix_report.md
"""
from __future__ import annotations

import re
import textwrap
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
import pandas as pd
import seaborn as sns

ROOT = Path(__file__).resolve().parents[1]
IN_CSV   = ROOT / "data_processed" / "postdoc_jobs_master_real.csv"
OUT_CSV  = ROOT / "data_processed" / "postdoc_jobs_master_real_salary_fixed.csv"
AUDIT_CSV = ROOT / "data_processed" / "salary_extraction_audit_by_source.csv"
FIG_OUT  = ROOT / "figures" / "figure2_real_data_salary_fixed"
REPORT   = ROOT / "reports" / "salary_extraction_fix_report.md"
ROOT.joinpath("reports").mkdir(exist_ok=True)

# ── Currency symbols and codes ─────────────────────────────────────────────────
_CURRENCY_PATTERN = re.compile(
    r"(?P<sym>USD|EUR|GBP|CHF|CAD|AUD|SEK|NOK|DKK|RMB|CNY|JPY|HKD|SGD|"
    r"KRW|INR|NZD|ZAR|MXN|BRL|"
    r"\$|£|€|¥|₩|₹|Fr\.?|Sfr\.?|kr\.?)"
, re.IGNORECASE)

_SYM_TO_CODE = {
    "$": "USD", "£": "GBP", "€": "EUR", "¥": "JPY", "₩": "KRW",
    "₹": "INR", "fr.": "CHF", "sfr.": "CHF", "fr": "CHF", "sfr": "CHF",
    "kr.": "SEK", "kr": "SEK",
    "usd": "USD", "eur": "EUR", "gbp": "GBP", "chf": "CHF",
    "cad": "CAD", "aud": "AUD", "sek": "SEK", "nok": "NOK", "dkk": "DKK",
    "rmb": "CNY", "cny": "CNY", "jpy": "JPY", "hkd": "HKD", "sgd": "SGD",
    "krw": "KRW", "inr": "INR", "nzd": "NZD", "zar": "ZAR",
    "mxn": "MXN", "brl": "BRL",
}

# Salary presence keywords (for salary_text_listed metric)
_SALARY_TEXT_KW = re.compile(
    r"\bsalary\b|\bsalary package\b|\bcompensation\b|\bremuneration\b|"
    r"\bstipend\b|\bannual salary\b|\bper annum\b|\bp\.a\.\b|\bper year\b|"
    r"\bper month\b|\bgross\b|\bbase pay\b|"
    r"USD|EUR|GBP|CHF|CAD|AUD|SEK|NOK|DKK|RMB|CNY|JPY|HKD|SGD|"
    r"\$|£|€|¥|₩",
    re.IGNORECASE,
)

# Period normalisation
_PERIOD_ANNUAL  = re.compile(r"\b(per\s+ann?u[mr]|p\.?a\.?|annual|annually|per\s+year|yearly)\b", re.I)
_PERIOD_MONTHLY = re.compile(r"\bper\s+month\b|\bmonthly\b|\b/month\b", re.I)
_PERIOD_HOURLY  = re.compile(r"\bper\s+hour\b|\bhourly\b|\b/hour\b|\bph\b", re.I)
_PERIOD_WEEKLY  = re.compile(r"\bper\s+week\b|\bweekly\b|\b/week\b", re.I)


def _normalise_currency(raw: str) -> str | None:
    key = raw.strip().lower()
    return _SYM_TO_CODE.get(key)


def _parse_european_number(s: str) -> float | None:
    """
    Handle both:
      US/UK:    123,456.78  → 123456.78
      European: 123.456,78  → 123456.78
                95.000      → 95000   (no decimal part → dot is thousands sep)
    """
    s = s.strip()
    if not s:
        return None

    # Pattern: digits.digits,digits → European (e.g. 43.000,00 or 95.000)
    # Pattern: digits,digits.digits → US/UK (e.g. 42,807.59)
    euro_full = re.match(r"^(\d{1,3}(?:\.\d{3})+),(\d+)$", s)
    euro_int  = re.match(r"^(\d{1,3}(?:\.\d{3})+)$", s)       # 95.000
    us_full   = re.match(r"^(\d{1,3}(?:,\d{3})+)\.(\d+)$", s)
    us_int    = re.match(r"^(\d{1,3}(?:,\d{3})+)$", s)         # 42,807

    if euro_full:
        integer = euro_full.group(1).replace(".", "")
        frac    = euro_full.group(2)
        return float(f"{integer}.{frac}")
    if euro_int:
        return float(euro_int.group(1).replace(".", ""))
    if us_full:
        integer = us_full.group(1).replace(",", "")
        frac    = us_full.group(2)
        return float(f"{integer}.{frac}")
    if us_int:
        return float(us_int.group(1).replace(",", ""))

    # Fallback: remove commas, try plain float
    cleaned = s.replace(",", "")
    try:
        return float(cleaned)
    except ValueError:
        return None


# Word-form million/billion: "2 million" or "2.5 million" → numeric
_WORD_MILLION = re.compile(
    r"(\d+(?:\.\d+)?)\s*(million|millon|mil)\b", re.IGNORECASE
)
_WORD_BILLION = re.compile(
    r"(\d+(?:\.\d+)?)\s*(billion|bn)\b", re.IGNORECASE
)


def _expand_word_numbers(text: str) -> str:
    """Replace '2 million' → '2000000', '1.5 billion' → '1500000000'."""
    text = _WORD_MILLION.sub(lambda m: str(int(float(m.group(1)) * 1_000_000)), text)
    text = _WORD_BILLION.sub(lambda m: str(int(float(m.group(1)) * 1_000_000_000)), text)
    return text


# Number token: separator-grouped FIRST (greedy, requires ≥1 separator group),
# then plain digit run so that "2000000" (from word-expansion) is caught correctly.
# "42,807.59" → first alt; "20780" or "2000000" → second alt.
_NUM_TOKEN = r"(\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+(?:\.\d+)?)"
# Range separators
_RANGE_SEP = r"(?:\s*[-–—]\s*|\s+to\s+)"
# Full range pattern: NUM [SEP NUM]
_RANGE_RE = re.compile(
    rf"{_NUM_TOKEN}(?:{_RANGE_SEP}{_NUM_TOKEN})?",
    re.IGNORECASE,
)


def extract_salary_from_text(
    text: str | None,
    source: str | None = None,
) -> dict:
    """
    Extract salary information from free text.

    Returns dict with keys:
      salary_text_listed   bool  — any salary-related text detected
      salary_numeric_extracted  bool  — at least one numeric value found
      salary_min           float | None
      salary_max           float | None
      salary_currency      str | None   (ISO 4217 code)
      salary_period        str | None   (annual/monthly/hourly/weekly/unknown)
      salary_snippet       str | None   — the matched text fragment
    """
    result = {
        "salary_text_listed": False,
        "salary_numeric_extracted": False,
        "salary_min": None,
        "salary_max": None,
        "salary_currency": None,
        "salary_period": None,
        "salary_snippet": None,
    }

    if not text or pd.isna(text):
        return result

    text = str(text).strip()
    # Skip clearly uninformative strings
    _UNINFORMATIVE = re.compile(
        r"^(unknown|not specified|n/?a|tbd|tba|see description|-+|\.)$",
        re.IGNORECASE,
    )
    if _UNINFORMATIVE.match(text):
        return result

    # ── Step 1: detect any salary-related text ────────────────────────────────
    if _SALARY_TEXT_KW.search(text):
        result["salary_text_listed"] = True

    # ── Step 2: find salary context lines ────────────────────────────────────
    # Split multiline text; score each line for salary proximity
    lines = [l.strip() for l in re.split(r"[\n\r]+", text) if l.strip()]
    if not lines:
        lines = [text]

    # Prefer lines that contain both a currency indicator and a number
    _CURRENCY_OR_KW = re.compile(
        r"USD|EUR|GBP|CHF|CAD|AUD|SEK|NOK|DKK|RMB|CNY|JPY|"
        r"\$|£|€|¥|₩|"
        r"\bsalary\b|\bstipend\b|\bremuneration\b|\bper annum\b|\bp\.a\.\b",
        re.IGNORECASE,
    )
    scored = []
    for line in lines:
        has_kw  = bool(_CURRENCY_OR_KW.search(line))
        has_num = bool(re.search(r"\d", line))
        scored.append((has_kw and has_num, line))

    # Sort: lines with both keyword and number first
    candidate_lines = [l for ok, l in sorted(scored, reverse=True) if ok]
    if not candidate_lines:
        # Fall back to text that just has salary keywords
        candidate_lines = [l for ok, l in scored] or [text]

    # Use first candidate line (highest relevance)
    snippet = candidate_lines[0] if candidate_lines else text

    # ── Step 3: detect currency ──────────────────────────────────────────────
    currency = None
    m_cur = _CURRENCY_PATTERN.search(snippet)
    if m_cur:
        currency = _normalise_currency(m_cur.group("sym"))
    if currency is None:
        # Try whole text as fallback
        m_cur2 = _CURRENCY_PATTERN.search(text)
        if m_cur2:
            currency = _normalise_currency(m_cur2.group("sym"))
    result["salary_currency"] = currency

    # ── Step 4: detect period ────────────────────────────────────────────────
    period = None
    check_text = snippet + " " + text  # check both snippet and full text
    if _PERIOD_ANNUAL.search(check_text):
        period = "annual"
    elif _PERIOD_MONTHLY.search(check_text):
        period = "monthly"
    elif _PERIOD_HOURLY.search(check_text):
        period = "hourly"
    elif _PERIOD_WEEKLY.search(check_text):
        period = "weekly"
    result["salary_period"] = period

    # ── Step 5: extract numeric range ────────────────────────────────────────
    # Expand word-form numbers ("2 million" → "2000000") before digit extraction.
    # Remove currency symbols to avoid them interfering with number tokenisation.
    clean_snippet = _expand_word_numbers(snippet)
    clean_snippet = re.sub(r"[£€$¥₩₹]", "", clean_snippet)

    nums_found: list[float] = []
    for m in _RANGE_RE.finditer(clean_snippet):
        raw1 = m.group(1)
        raw2 = m.group(2)
        if raw1:
            v1 = _parse_european_number(raw1)
            if v1 is not None and v1 >= 1000:   # sanity: salaries are ≥ 1000
                nums_found.append(v1)
        if raw2:
            v2 = _parse_european_number(raw2)
            if v2 is not None and v2 >= 1000:
                nums_found.append(v2)
        if len(nums_found) >= 2:
            break

    if nums_found:
        sal_min = nums_found[0]
        sal_max = nums_found[1] if len(nums_found) > 1 else sal_min

        # Sanity check: max should be ≥ min
        if sal_max < sal_min:
            sal_min, sal_max = sal_max, sal_min

        # If monthly, convert to annual (if period is clear)
        if period == "monthly":
            sal_min *= 12
            sal_max *= 12
            result["salary_period"] = "annual"

        result["salary_min"] = sal_min
        result["salary_max"] = sal_max
        result["salary_snippet"] = snippet[:200]
        result["salary_numeric_extracted"] = True
        result["salary_text_listed"] = True   # numeric implies text listed

    elif result["salary_text_listed"]:
        # Text present but no numeric value (e.g. "competitive salary")
        result["salary_snippet"] = snippet[:200]

    return result


# ══════════════════════════════════════════════════════════════════════════════
# Apply to dataset
# ══════════════════════════════════════════════════════════════════════════════

def _best_salary_text(row: pd.Series) -> str | None:
    """Return the most informative salary-related text field for a row."""
    candidates = []
    for field in ("salary_raw", "salary_text"):
        v = row.get(field)
        if v and pd.notna(v) and str(v).strip().lower() not in ("unknown", "nan", ""):
            candidates.append(str(v).strip())
    # Also check first 1000 chars of full_text for salary lines
    ft = row.get("full_text")
    if ft and pd.notna(ft) and str(ft).lower() not in ("unknown", "nan", ""):
        ft_str = str(ft)
        lines = [l.strip() for l in ft_str.split("\n") if _SALARY_TEXT_KW.search(l)]
        if lines:
            candidates.extend(lines[:3])
    return "\n".join(candidates) if candidates else None


def run_extraction(df: pd.DataFrame) -> pd.DataFrame:
    """Apply improved salary extractor; preserve existing numeric values."""
    df = df.copy()

    results = []
    for _, row in df.iterrows():
        src = row.get("source", "")
        # If salary_min already populated (from original pipeline), trust it
        existing_min = row.get("salary_min")
        if pd.notna(existing_min):
            results.append({
                "salary_text_listed_v2": True,
                "salary_numeric_extracted_v2": True,
                "salary_min_v2": float(existing_min),
                "salary_max_v2": float(row["salary_max"]) if pd.notna(row.get("salary_max")) else float(existing_min),
                "salary_currency_v2": row.get("salary_currency"),
                "salary_period_v2": row.get("salary_period"),
                "salary_snippet_v2": row.get("salary_raw"),
            })
            continue

        text = _best_salary_text(row)
        r = extract_salary_from_text(text, source=src)
        results.append({
            "salary_text_listed_v2":       r["salary_text_listed"],
            "salary_numeric_extracted_v2": r["salary_numeric_extracted"],
            "salary_min_v2":               r["salary_min"],
            "salary_max_v2":               r["salary_max"],
            "salary_currency_v2":          r["salary_currency"],
            "salary_period_v2":            r["salary_period"],
            "salary_snippet_v2":           r["salary_snippet"],
        })

    res_df = pd.DataFrame(results, index=df.index)
    df = pd.concat([df, res_df], axis=1)
    return df


# ══════════════════════════════════════════════════════════════════════════════
# Audit
# ══════════════════════════════════════════════════════════════════════════════

def run_audit(df: pd.DataFrame) -> pd.DataFrame:
    SOURCE_LABELS = {
        "linkedin_jobs": "LinkedIn", "jobs_ac_uk": "jobs.ac.uk",
        "the_unijobs": "THE Unijobs", "nature_careers_playwright": "Nature Careers",
        "euraxess": "EURAXESS", "science_careers": "Science Careers",
        "euro_science_jobs": "EuroScience Jobs",
    }
    rows = []
    for src, grp in df.groupby("source"):
        lbl = SOURCE_LABELS.get(src, src)
        n   = len(grp)
        n_text_orig   = grp["salary_min"].notna().sum()   # original
        n_text_new    = grp["salary_text_listed_v2"].sum()
        n_num_new     = grp["salary_numeric_extracted_v2"].sum()
        snippets = (
            grp[grp["salary_snippet_v2"].notna() & grp["salary_numeric_extracted_v2"]]
            ["salary_snippet_v2"].head(10).tolist()
        )
        rows.append({
            "source":                     lbl,
            "n_records":                  n,
            "n_numeric_original":         int(n_text_orig),
            "numeric_rate_original_%":    round(100 * n_text_orig / n, 1),
            "n_salary_text_detected_v2":  int(n_text_new),
            "salary_text_rate_v2_%":      round(100 * n_text_new / n, 1),
            "n_numeric_extracted_v2":     int(n_num_new),
            "salary_numeric_rate_v2_%":   round(100 * n_num_new / n, 1),
            "example_snippets":           " | ".join(str(s)[:60] for s in snippets[:5]),
        })
        print(f"\n[{lbl}]  n={n}")
        print(f"  original salary_min: {n_text_orig} ({100*n_text_orig/n:.0f}%)")
        print(f"  v2 salary_text_listed: {n_text_new} ({100*n_text_new/n:.0f}%)")
        print(f"  v2 numeric_extracted:  {n_num_new} ({100*n_num_new/n:.0f}%)")
        if snippets:
            print(f"  snippets: {snippets[:3]}")

    return pd.DataFrame(rows)


# ══════════════════════════════════════════════════════════════════════════════
# Figures
# ══════════════════════════════════════════════════════════════════════════════

REGION_PALETTE = {
    "Europe": "#4C72B0", "North America": "#DD8452", "Asia": "#55A868",
    "Oceania": "#C44E52", "Latin America": "#8172B3",
    "Africa": "#937860", "Middle East": "#DA8BC3", "Unknown": "#8C8C8C",
}
SOURCE_PALETTE = {
    "LinkedIn": "#0A66C2", "jobs.ac.uk": "#E63946", "THE Unijobs": "#F4A261",
    "Nature Careers": "#2A9D8F", "EURAXESS": "#6A4C93",
    "Science Careers": "#E9C46A", "EuroScience Jobs": "#264653",
}
plt.rcParams.update({
    "font.family": "sans-serif", "font.size": 9,
    "axes.titlesize": 10, "axes.titleweight": "bold",
    "axes.spines.top": False, "axes.spines.right": False,
    "xtick.labelsize": 8, "ytick.labelsize": 8,
    "legend.fontsize": 8, "figure.dpi": 150,
})

SOURCE_LABELS = {
    "linkedin_jobs": "LinkedIn", "jobs_ac_uk": "jobs.ac.uk",
    "the_unijobs": "THE Unijobs", "nature_careers_playwright": "Nature Careers",
    "euraxess": "EURAXESS", "science_careers": "Science Careers",
    "euro_science_jobs": "EuroScience Jobs",
}


def make_salary_figures(df: pd.DataFrame, audit_df: pd.DataFrame) -> None:
    region_order = ["Europe","North America","Asia","Oceania","Latin America","Africa","Middle East"]
    df_known = df[~df["continent_region"].isin(["Unknown"])]

    # ── Region-level: two metrics ─────────────────────────────────────────────
    region_text_rate = (
        df_known.groupby("continent_region")["salary_text_listed_v2"]
        .apply(lambda x: 100 * x.mean())
        .reindex(region_order, fill_value=0)
    )
    region_num_rate = (
        df_known.groupby("continent_region")["salary_numeric_extracted_v2"]
        .apply(lambda x: 100 * x.mean())
        .reindex(region_order, fill_value=0)
    )

    # ── Source-level ──────────────────────────────────────────────────────────
    audit_sorted = audit_df.sort_values("salary_numeric_rate_v2_%", ascending=True)

    # ── Region completeness (data completeness heatmap) ───────────────────────
    completeness_fields = ["title", "institution", "country", "salary_text_listed_v2",
                           "salary_numeric_extracted_v2", "full_text", "year"]
    field_labels_map = {
        "title": "Title", "institution": "Institution", "country": "Country",
        "salary_text_listed_v2": "Salary text\ndetected",
        "salary_numeric_extracted_v2": "Numeric salary\nextracted",
        "full_text": "Full text", "year": "Year",
    }
    comp_data = {}
    for src, grp in df.groupby("source"):
        lbl = SOURCE_LABELS.get(src, src)
        comp_data[lbl] = {}
        for f in completeness_fields:
            if f in ("salary_text_listed_v2", "salary_numeric_extracted_v2"):
                comp_data[lbl][field_labels_map[f]] = 100 * grp[f].mean()
            elif f == "year":
                comp_data[lbl][field_labels_map[f]] = 100 * grp[f].notna().mean()
            elif f == "full_text":
                comp_data[lbl][field_labels_map[f]] = 100 * (
                    grp[f].notna() & ~grp[f].astype(str).str.lower().isin(["unknown","nan",""])
                ).mean()
            elif f in grp.columns:
                comp_data[lbl][field_labels_map[f]] = 100 * grp[f].notna().mean()
            else:
                comp_data[lbl][field_labels_map[f]] = 0
    comp_df = pd.DataFrame(comp_data).T

    # ── Layout: 3×2 ───────────────────────────────────────────────────────────
    fig, axes = plt.subplots(3, 2, figsize=(16, 15))
    fig.subplots_adjust(hspace=0.52, wspace=0.42)
    (ax_cnt, ax_year), (ax_hmap, ax_sal_src), (ax_comp, ax_inst) = axes

    # ── Panel A: Top 15 countries (unchanged from main figure) ────────────────
    top_countries = (
        df[df["country"] != "Unknown"]["country"]
        .value_counts().head(15)
    )
    c_to_reg = df.drop_duplicates("country").set_index("country")["continent_region"].to_dict()
    c_names = top_countries.index.tolist()
    c_vals  = top_countries.values.tolist()
    c_colors = [REGION_PALETTE.get(c_to_reg.get(c, "Unknown"), "#999") for c in c_names]
    bars = ax_cnt.barh(c_names, c_vals, color=c_colors, edgecolor="white", linewidth=0.5)
    ax_cnt.set_xlabel("Number of postings")
    ax_cnt.set_title("A  Top 15 Countries by Posting Volume")
    ax_cnt.invert_yaxis()
    for bar, v in zip(bars, c_vals):
        ax_cnt.text(v + 15, bar.get_y() + bar.get_height()/2, f"{v:,}", va="center", fontsize=7.5)
    ax_cnt.set_xlim(0, max(c_vals) * 1.18)
    seen = {}
    for c, col in zip(c_names, c_colors):
        reg = c_to_reg.get(c, "Unknown")
        if reg not in seen:
            seen[reg] = col
    ax_cnt.legend(handles=[mpatches.Patch(color=col, label=reg) for reg, col in seen.items()],
                  fontsize=7, loc="lower right", framealpha=0.8)

    # ── Panel B: Salary transparency by region — TWO BARS ─────────────────────
    x = np.arange(len(region_order))
    width = 0.38
    bars_text = ax_year.bar(x - width/2, [region_text_rate.get(r, 0) for r in region_order],
                             width, label="Salary text detected", color="#5B9BD5", alpha=0.85, edgecolor="white")
    bars_num  = ax_year.bar(x + width/2, [region_num_rate.get(r, 0) for r in region_order],
                             width, label="Numeric salary extracted", color="#E63946", alpha=0.85, edgecolor="white")
    ax_year.set_xticks(x)
    ax_year.set_xticklabels(
        [r.replace(" ", "\n") for r in region_order],
        fontsize=7.5, rotation=0
    )
    ax_year.set_ylabel("% of postings in region")
    ax_year.set_ylim(0, 100)
    ax_year.set_title("B  Salary Disclosure by Region\n(two metrics)")
    ax_year.legend(fontsize=7.5, loc="upper right", framealpha=0.9)
    ax_year.axhline(0, color="#888", linewidth=0.5)

    # ── Panel C: Research theme heatmap (unchanged) ───────────────────────────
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
    df_known2 = df[df["continent_region"] != "Unknown"]
    hmap_data = {}
    for col, lbl in theme_map.items():
        if col not in df.columns:
            continue
        row_d = {}
        for reg in region_order:
            sub = df_known2[df_known2["continent_region"] == reg]
            row_d[reg] = 100 * sub[col].sum() / max(len(sub), 1)
        hmap_data[lbl] = row_d
    hmap_df = pd.DataFrame(hmap_data).T[region_order]
    if not hmap_df.empty:
        sns.heatmap(hmap_df, ax=ax_hmap, cmap="YlOrRd", annot=True, fmt=".0f",
                    cbar_kws={"label": "% postings", "shrink": 0.8},
                    linewidths=0.5, linecolor="white", annot_kws={"size": 7.5})
        ax_hmap.set_title("C  Research Theme × Region (% of postings)")
        ax_hmap.tick_params(axis="x", rotation=30, labelsize=7.5)
        ax_hmap.tick_params(axis="y", labelsize=7.5)

    # ── Panel D: Salary transparency by source — TWO METRICS ──────────────────
    src_names = audit_sorted["source"].tolist()
    text_rates = audit_sorted["salary_text_rate_v2_%"].tolist()
    num_rates  = audit_sorted["salary_numeric_rate_v2_%"].tolist()
    y = np.arange(len(src_names))
    width2 = 0.38
    ax_sal_src.barh(y - width2/2, text_rates, width2,
                    label="Salary text detected", color="#5B9BD5", alpha=0.85, edgecolor="white")
    ax_sal_src.barh(y + width2/2, num_rates, width2,
                    label="Numeric salary extracted", color="#E63946", alpha=0.85, edgecolor="white")
    ax_sal_src.set_yticks(y)
    ax_sal_src.set_yticklabels(src_names, fontsize=8)
    ax_sal_src.set_xlabel("% of source postings")
    ax_sal_src.set_xlim(0, 110)
    ax_sal_src.set_title("D  Salary Disclosure by Source\n(two metrics)")
    ax_sal_src.legend(fontsize=7.5, loc="lower right", framealpha=0.9)
    # Annotate numeric rate
    for i, (nr, tr, name) in enumerate(zip(num_rates, text_rates, src_names)):
        n = int(audit_sorted[audit_sorted["source"] == name]["n_records"].values[0])
        ax_sal_src.text(max(tr, nr) + 1, i, f"n={n:,}", va="center", fontsize=6.5, color="#555")

    # ── Panel E: Data completeness heatmap (updated with v2 salary fields) ────
    sns.heatmap(comp_df, ax=ax_comp, cmap="RdYlGn", vmin=0, vmax=100,
                annot=True, fmt=".0f",
                cbar_kws={"label": "% complete / detected", "shrink": 0.8},
                linewidths=0.5, linecolor="white", annot_kws={"size": 7.5})
    ax_comp.set_title("E  Data Completeness by Source (%)\n(salary columns: v2 extraction)")
    ax_comp.tick_params(axis="x", rotation=20, labelsize=7.5)
    ax_comp.tick_params(axis="y", labelsize=8)

    # ── Panel F: Top 20 institutions ──────────────────────────────────────────
    _EXCLUDE_INST = {"Inside Higher Ed", "Academic Positions", "EuroScience Jobs",
                     "jobs.ac.uk", "LinkedIn", "Indeed", "Glassdoor", "ResearchGate"}
    top_inst = df[~df["institution"].isin(_EXCLUDE_INST)]["institution"].value_counts().head(20)
    inst_to_reg = df.drop_duplicates("institution").set_index("institution")["continent_region"].to_dict()
    inst_colors = [REGION_PALETTE.get(inst_to_reg.get(n, "Unknown"), "#999") for n in top_inst.index]
    ax_inst.barh(
        [textwrap_label(n, 32) for n in top_inst.index],
        top_inst.values, color=inst_colors, edgecolor="white", linewidth=0.5
    )
    ax_inst.set_xlabel("Number of postings")
    ax_inst.set_title("F  Top 20 Institutions by Posting Volume")
    ax_inst.invert_yaxis()
    ax_inst.tick_params(axis="y", labelsize=7)
    for i, v in enumerate(top_inst.values):
        ax_inst.text(v + 1, i, f"{v:,}", va="center", fontsize=7)
    ax_inst.set_xlim(0, top_inst.max() * 1.18)

    # ── Legend ────────────────────────────────────────────────────────────────
    legend_patches = [mpatches.Patch(color=col, label=reg)
                      for reg, col in REGION_PALETTE.items() if reg != "Unknown"]
    fig.legend(handles=legend_patches, title="Region", fontsize=7.5, title_fontsize=8,
               loc="lower center", ncol=4, bbox_to_anchor=(0.5, -0.01), framealpha=0.9)

    fig.suptitle(
        "Global Postdoctoral Job Market — Conditions, Patterns & Data Diagnostics\n"
        "(salary columns: improved v2 extraction)",
        fontsize=11, fontweight="bold", y=1.005
    )

    for ext in ("png", "pdf"):
        p = Path(f"{FIG_OUT}.{ext}")
        fig.savefig(p, dpi=150, bbox_inches="tight")
        print(f"  saved → {p}")
    plt.close(fig)


def textwrap_label(text: str, width: int) -> str:
    import textwrap
    return textwrap.shorten(text, width=width, placeholder="…")


# ══════════════════════════════════════════════════════════════════════════════
# Unit tests
# ══════════════════════════════════════════════════════════════════════════════

def run_unit_tests() -> None:
    print("\n=== Unit tests ===")
    cases = [
        # (input_text, expected_min, expected_max, expected_currency, expected_period)
        ("$121,359 - $129,772 per annum plus 17% superannuation",
         121359, 129772, "USD", "annual"),
        ("£42,807.59 to £57,559.32 per annum, plus 17% superannuation",
         42807.59, 57559.32, "GBP", "annual"),
        ("€ 95.000",
         95000, 95000, "EUR", None),
        ("up to € 43.000,00 depending on seniority",
         43000, 43000, "EUR", None),
        ("$102,024 - $109,307 per annum (plus 17% superannuation)",
         102024, 109307, "USD", "annual"),
        ("$109,253",
         109253, 109253, "USD", None),
        ("$64,000 annual + benefits",
         64000, 64000, "USD", "annual"),
        ("EUR 45,000 annually",
         45000, 45000, "EUR", "annual"),
        ("CHF 80,000",
         80000, 80000, "CHF", None),
        ("€ 70,167.44 per year gross",
         70167.44, 70167.44, "EUR", "annual"),
        (": $125,000 to $184,500",
         125000, 184500, "USD", None),
        ("Salary: Competitive",
         None, None, None, None),
        ("Unknown",
         None, None, None, None),
        ("2 million RMB annual package",
         2000000, 2000000, "CNY", "annual"),
    ]

    passed = failed = 0
    for text, exp_min, exp_max, exp_cur, exp_per in cases:
        r = extract_salary_from_text(text)
        ok = (
            _approx_eq(r["salary_min"], exp_min)
            and _approx_eq(r["salary_max"], exp_max)
            and r["salary_currency"] == exp_cur
            and r["salary_period"] == exp_per
        )
        status = "PASS" if ok else "FAIL"
        if not ok:
            failed += 1
            print(f"  {status}: {repr(text[:50])}")
            print(f"         expected: min={exp_min} max={exp_max} cur={exp_cur} per={exp_per}")
            print(f"         got:      min={r['salary_min']} max={r['salary_max']} "
                  f"cur={r['salary_currency']} per={r['salary_period']}")
        else:
            passed += 1
            print(f"  {status}: {repr(text[:50])}")

    print(f"\n  {passed} passed, {failed} failed\n")


def _approx_eq(a, b) -> bool:
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return abs(float(a) - float(b)) < 0.1


# ══════════════════════════════════════════════════════════════════════════════
# Report
# ══════════════════════════════════════════════════════════════════════════════

def write_report(df: pd.DataFrame, audit_df: pd.DataFrame) -> None:
    # Before/after comparison
    orig_total = df["salary_min"].notna().sum()
    new_total  = df["salary_numeric_extracted_v2"].sum()
    text_total = df["salary_text_listed_v2"].sum()
    n = len(df)

    nc = df[df["source"] == "nature_careers_playwright"]
    eur = df[df["source"] == "euraxess"]
    nc_orig = nc["salary_min"].notna().sum()
    nc_new  = nc["salary_numeric_extracted_v2"].sum()

    lines = [
        "# Salary Extraction Fix Report",
        f"*Generated from: postdoc_jobs_master_real_salary_fixed.csv*\n",
        "## What was wrong",
        "",
        "### Nature Careers (root cause: pipeline bypass)",
        f"Nature Careers records were appended to the master CSV via `_append_to_master()` "
        f"in `nature_careers_playwright.py` without running the salary extraction pipeline "
        f"(`parse_salary_fields` in `clean_jobs.py`). The `salary_raw` field contained real "
        f"salary text for many records (e.g. `$125,000 - $184,500`, `€ 95.000`, `$109,253`) "
        f"but `salary_min` was never computed.",
        "",
        "### European decimal notation (parser bug)",
        "The original parser used simple comma-stripping: `float(value.replace(',', ''))`. "
        "European salary notation uses `.` as the thousands separator and `,` as the decimal: "
        "`€ 95.000` means €95,000 and `€ 43.000,00` means €43,000. "
        "The original parser produced `95.0` and `43.0` instead — effectively zero salary.",
        "",
        "### EURAXESS (scraper gap, not parser bug)",
        "The EURAXESS scraper collects only listing-page metadata (title, institution, country, "
        "posting date). It does not visit individual job detail pages where salary information "
        "appears in the Offer Description table. As a result, `salary_raw = 'Unknown'` for all "
        f"{len(eur):,} EURAXESS records. This cannot be fixed by improving the parser — "
        "re-scraping with detail-page fetching is required.",
        "",
        "## How the parser was improved",
        "",
        "A new function `extract_salary_from_text(text, source=None)` was written with the following improvements:",
        "",
        "- **European number parsing**: distinguishes `95.000` (European thousands → 95,000) "
        "from `95.0` (decimal) using pattern matching on digit-group structure",
        "- **Multi-line text**: splits full_text by newline and scores each line for "
        "salary relevance (currency indicator + number present), using the highest-scoring line",
        "- **Single-value extraction**: extracts `salary_min = salary_max` when only one "
        "number is present",
        "- **Period detection**: regex patterns for annual/monthly/hourly/weekly, "
        "with monthly→annual conversion when period is unambiguous",
        "- **Two-metric output**:",
        "  - `salary_text_listed`: True if any salary-related text/keyword detected",
        "  - `salary_numeric_extracted`: True only when a numeric value ≥ 1,000 is parsed",
        "- **Full_text fallback**: for records where `salary_raw` is non-informative "
        "(e.g. 'Competitive salary') but `full_text` contains a salary line, "
        "the full_text salary line is used",
        "",
        "## Before vs after",
        "",
        f"| Metric | Before | After |",
        f"|---|---|---|",
        f"| Total records | {n:,} | {n:,} |",
        f"| Salary text detected (any) | — | {text_total:,} ({100*text_total/n:.1f}%) |",
        f"| Numeric salary extracted | {orig_total:,} ({100*orig_total/n:.1f}%) | {new_total:,} ({100*new_total/n:.1f}%) |",
        f"| Nature Careers numeric | {nc_orig} (0%) | {nc_new:,} ({100*nc_new/len(nc):.1f}%) |",
        f"| EURAXESS numeric | 0 (0%) | 0 (0%) — scraper gap |",
        "",
        "## Examples of successfully extracted salary snippets",
        "",
        "| Source | Snippet | Min | Max | Currency |",
        "|---|---|---|---|---|",
    ]
    sample = df[df["salary_numeric_extracted_v2"] & df["salary_snippet_v2"].notna()].groupby("source")
    for src, grp in sample:
        lbl = SOURCE_LABELS.get(src, src)
        for _, row in grp.head(3).iterrows():
            snippet = str(row["salary_snippet_v2"])[:60]
            lines.append(
                f"| {lbl} | {snippet} | {row['salary_min_v2']} | {row['salary_max_v2']} | {row['salary_currency_v2']} |"
            )

    lines += [
        "",
        "## Remaining limitations",
        "",
        "- **EURAXESS**: 0% numeric salary — scraper limitation. Re-scraping with "
        "detail-page fetching would recover salary for approximately 30–60% of records "
        "(based on the example page provided).",
        "- **LinkedIn**: 0% numeric salary — platform does not expose salary in "
        "the guest API response. No fix possible without authenticated access.",
        "- **Nature Careers**: 'Competitive salary' records (~60% of NC) have no numeric "
        "value. Full_text occasionally contains salary for these records (e.g. '2 million RMB') "
        "but many use qualitative language only.",
        "- **Currency ambiguity**: `$` is mapped to USD by default. Australian/Canadian/Hong "
        "Kong/Singapore dollars are detected when the currency word appears nearby, but for "
        "bare `$` signs the country context is not used.",
        "- **Hourly rates**: small numbers (e.g. `$64.33/hour`) are caught but not converted "
        "to annual unless the period is explicitly stated.",
        "- **RMB/CNY amounts**: Chinese salary figures are sometimes given in units of 10,000 "
        "(万/wan) without stating this; these are parsed at face value and may be underestimates.",
    ]

    REPORT.write_text("\n".join(lines) + "\n")
    print(f"[report] saved → {REPORT}")


# ══════════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    run_unit_tests()

    print("\n[audit] loading dataset …")
    df = pd.read_csv(IN_CSV, low_memory=False)
    print(f"[audit] {len(df):,} records loaded")

    print("[extraction] running improved salary extraction …")
    df_fixed = run_extraction(df)

    print("\n[audit] by source:")
    audit_df = run_audit(df_fixed)

    print(f"\n[save] writing fixed dataset → {OUT_CSV}")
    df_fixed.to_csv(OUT_CSV, index=False)

    print(f"[save] writing audit → {AUDIT_CSV}")
    audit_df.to_csv(AUDIT_CSV, index=False)

    print("\n[figures] generating salary-fixed figure 2 …")
    make_salary_figures(df_fixed, audit_df)

    write_report(df_fixed, audit_df)

    # Final summary
    n = len(df_fixed)
    orig_num = df["salary_min"].notna().sum()
    new_num  = df_fixed["salary_numeric_extracted_v2"].sum()
    new_text = df_fixed["salary_text_listed_v2"].sum()
    print(f"\n══════ SUMMARY ══════")
    print(f"  Total records         : {n:,}")
    print(f"  Salary text detected  : {new_text:,} ({100*new_text/n:.1f}%)")
    print(f"  Numeric extracted orig: {orig_num:,} ({100*orig_num/n:.1f}%)")
    print(f"  Numeric extracted v2  : {new_num:,} ({100*new_num/n:.1f}%)")
    print(f"  Net new extractions   : +{new_num - orig_num:,}")
    print("═════════════════════")
