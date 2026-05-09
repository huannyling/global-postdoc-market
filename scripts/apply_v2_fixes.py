"""
Targeted data cleaning — three issues identified in v2_sanity_check.md.

Fix 1: Region normalization
  - Remap continent_region "Asia-Pacific" → correct canonical region
    Hong Kong, Singapore → "Asia"
    Australia → "Oceania"
  - Applied to analysis_geography.csv (primary) and propagated to all analysis datasets.

Fix 2: Salary outliers
  - Null salary values where salary_raw matches budget/funding/grade/superannuation patterns
  - Null salary_min_v2 > 1,000,000 for hard-currency sources (EUR, USD, GBP, CAD, CHF, AUD)
  - Re-parse EU decimal format (3.598 → 3598, 5.014,30 → 5014.30)
  - Re-parse K-suffix ($62K → 62000)
  - Applied to analysis_salary_transparency.csv only. Master CSV NOT modified.

Fix 3: Date source type
  - Add date_source_type column: "posting_date" | "scrape_date" | "missing"
  - LinkedIn classified as "scrape_date" (~94% concentrated in scrape month)
  - All other sources with valid dates classified as "posting_date"
  - Rebuild analysis_time_clean.csv using only "posting_date" records (excl. LinkedIn)

Outputs:
  data_processed/analysis_geography_clean.csv
  data_processed/analysis_salary_clean.csv
  data_processed/analysis_time_clean.csv
  data_processed/analysis_full_text.csv  (unchanged — no fixes required)

No changes to master CSV or any raw data.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

ROOT     = Path(__file__).resolve().parents[1]
PROC_DIR = ROOT / "data_processed"

GEO_IN  = PROC_DIR / "analysis_geography.csv"
SAL_IN  = PROC_DIR / "analysis_salary_transparency.csv"
TIME_IN = PROC_DIR / "analysis_time.csv"

GEO_OUT  = PROC_DIR / "analysis_geography_clean.csv"
SAL_OUT  = PROC_DIR / "analysis_salary_clean.csv"
TIME_OUT = PROC_DIR / "analysis_time_clean.csv"

# ── Fix 1: region maps ────────────────────────────────────────────────────────

# continent_region label → correct canonical label
_REGION_LABEL_MAP = {
    "Asia-Pacific": None,  # resolve per country below
}

# country → correct continent_region (applied after label fix)
_COUNTRY_REGION_MAP = {
    "Hong Kong":   "Asia",
    "Singapore":   "Asia",
    "Australia":   "Oceania",
    "New Zealand": "Oceania",
}

# ── Fix 2: salary patterns ────────────────────────────────────────────────────

# salary_raw patterns that indicate non-salary content → null
_BAD_SALARY_PATTERNS = re.compile(
    r"\b(?:annual\s+)?budget\b"
    r"|\bfunding\b"
    r"|\bbillion\b"
    r"|\bmillion\b(?!\s*(?:yen|krw|won|jpy))"   # "million yen/KRW" can be valid
    r"|\bgrade\s+\d+\b"
    r"|\blevel\s+\d+\b"
    r"|\btvöd\b"                                  # German public-sector grade system
    r"|\bsuperannuation\b|\bsuper\s+\d+\s*%",
    re.IGNORECASE,
)

# Currencies where > 1,000,000 is implausible as a postdoc salary
_HARD_CURRENCIES = {"EUR", "USD", "GBP", "CAD", "CHF", "AUD", "DKK", "SEK", "NOK"}
_SOFT_CURRENCIES = {"KRW", "JPY", "CNY"}   # legitimate millions-range

# European number format: dots as thousand separators, comma as decimal
# Matches patterns like "3.598" (= 3,598) or "5.014,30" (= 5,014.30)
_EU_THOU = re.compile(r"\b(\d{1,3}(?:\.\d{3})+)(?:,(\d{1,2}))?\b")

# K/M suffix pattern: e.g. "$62K", "€30K"
_K_SUFFIX = re.compile(r"\b(\d+(?:\.\d+)?)\s*[Kk]\b")
_M_SUFFIX = re.compile(r"\b(\d+(?:\.\d+)?)\s*[Mm]\b")


def _eu_to_float(match: re.Match) -> str:
    """Convert EU number format match to standard decimal string."""
    whole = match.group(1).replace(".", "")   # remove thousand-sep dots
    frac  = match.group(2)
    return f"{whole}.{frac}" if frac else whole


def _reparse_salary(salary_raw: str) -> float | None:
    """
    Attempt to extract a plausible salary number from raw text after normalisation.
    Returns None if nothing plausible found.
    """
    if not salary_raw or pd.isna(salary_raw):
        return None
    text = str(salary_raw)

    # Step 1: expand K/M suffixes
    text = _K_SUFFIX.sub(lambda m: str(float(m.group(1)) * 1_000), text)
    text = _M_SUFFIX.sub(lambda m: str(float(m.group(1)) * 1_000_000), text)

    # Step 2: normalise EU decimal format
    text = _EU_THOU.sub(_eu_to_float, text)

    # Step 3: extract first plausible numeric value
    nums = re.findall(r"\d+(?:\.\d+)?", text)
    for n in nums:
        try:
            val = float(n)
            if 1_000 <= val <= 500_000:   # plausible annual/monthly salary range
                return val
        except ValueError:
            continue
    return None


# ── Fix 3: date source classification ────────────────────────────────────────

_SCRAPE_DATE_SOURCES = {"linkedin_jobs"}

_DATE_MIN = pd.Timestamp("2020-01-01")
_DATE_MAX = pd.Timestamp("2027-01-01")


def _classify_date_source(row: pd.Series) -> str:
    src    = str(row.get("source", ""))
    date   = row.get("posting_date", None)
    parsed = pd.to_datetime(date, errors="coerce")
    valid  = (
        parsed is not pd.NaT
        and pd.notna(parsed)
        and _DATE_MIN <= parsed <= _DATE_MAX
    )
    if src in _SCRAPE_DATE_SOURCES:
        return "scrape_date"
    elif valid:
        return "posting_date"
    else:
        return "missing"


# ══════════════════════════════════════════════════════════════════════════════
# Fix 1: region normalisation
# ══════════════════════════════════════════════════════════════════════════════

def fix_regions(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    before = df["continent_region"].value_counts().to_dict()

    # Step A: fix per-country overrides (authoritative)
    for country, region in _COUNTRY_REGION_MAP.items():
        mask = df["country"] == country
        df.loc[mask, "continent_region"] = region

    # Step B: remap any remaining "Asia-Pacific" labels not already fixed
    still_ap = df["continent_region"] == "Asia-Pacific"
    if still_ap.any():
        print(f"  [fix1] WARNING: {still_ap.sum()} records still 'Asia-Pacific' after country override:")
        print(df.loc[still_ap, ["country", "continent_region"]].to_string())
        df.loc[still_ap, "continent_region"] = "Asia"   # fallback

    after = df["continent_region"].value_counts().to_dict()
    stats = {
        "before": before,
        "after":  after,
        "records_changed": int(sum(
            abs(after.get(k, 0) - before.get(k, 0))
            for k in set(before) | set(after)
        ) // 2),
    }
    return df, stats


# ══════════════════════════════════════════════════════════════════════════════
# Fix 2: salary cleaning
# ══════════════════════════════════════════════════════════════════════════════

def fix_salary(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    n_total   = len(df)
    n_with    = df["salary_min_v2"].notna().sum() if "salary_min_v2" in df.columns else 0
    n_nulled  = 0
    n_reparsed = 0

    if "salary_min_v2" not in df.columns:
        return df, {"records_nulled": 0, "records_reparsed": 0}

    for idx, row in df.iterrows():
        raw      = str(row.get("salary_raw") or "")
        min_val  = row.get("salary_min_v2")
        currency = str(row.get("salary_currency_v2") or "")

        def _null_salary(df: pd.DataFrame, idx) -> None:
            df.loc[idx, "salary_min_v2"] = np.nan
            if "salary_max_v2" in df.columns:
                df.loc[idx, "salary_max_v2"] = np.nan
            # bool column — set to False rather than NA
            if "salary_numeric_extracted_v2" in df.columns:
                df.loc[idx, "salary_numeric_extracted_v2"] = False

        # --- Rule A: bad-pattern in salary_raw → null ---
        if _BAD_SALARY_PATTERNS.search(raw):
            _null_salary(df, idx)
            n_nulled += 1
            continue

        # --- Rule B: outlier > 1M in hard currency → null ---
        if (
            pd.notna(min_val)
            and float(min_val) > 1_000_000
            and currency in _HARD_CURRENCIES
        ):
            _null_salary(df, idx)
            n_nulled += 1
            continue

        # --- Rule C: implausibly low value → try reparse, else null ---
        if pd.notna(min_val) and float(min_val) < 100:
            reparsed = _reparse_salary(raw)
            if reparsed is not None:
                df.loc[idx, "salary_min_v2"] = reparsed
                n_reparsed += 1
            else:
                _null_salary(df, idx)
                n_nulled += 1

    # Recompute salary_numeric_extracted_v2 for reparsed records
    # (it might have been True based on the wrong value; keep True)
    # Nothing to do — we preserve the True flag for reparsed records.

    n_with_after = df["salary_min_v2"].notna().sum()
    stats = {
        "records_total":     n_total,
        "records_with_before": int(n_with),
        "records_nulled":    n_nulled,
        "records_reparsed":  n_reparsed,
        "records_with_after": int(n_with_after),
        "salary_min_median_after": float(df["salary_min_v2"].median()) if n_with_after > 0 else None,
        "salary_min_mean_after":   float(df["salary_min_v2"].mean())   if n_with_after > 0 else None,
        "salary_min_max_after":    float(df["salary_min_v2"].max())    if n_with_after > 0 else None,
    }
    return df, stats


# ══════════════════════════════════════════════════════════════════════════════
# Fix 3: date source type + rebuild time dataset
# ══════════════════════════════════════════════════════════════════════════════

def fix_dates(geo: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, dict]:
    """
    Add date_source_type to geo, return clean time dataset (posting_date only, no LinkedIn).
    """
    geo = geo.copy()
    geo["date_source_type"] = geo.apply(_classify_date_source, axis=1)

    # Build clean time dataset: true posting_date only, exclude LinkedIn
    mask_true = geo["date_source_type"] == "posting_date"
    tm_clean  = geo[mask_true].copy()

    # Parse and add helper columns
    tm_clean["posting_date_parsed"] = pd.to_datetime(
        tm_clean["posting_date"], errors="coerce", utc=True
    ).dt.tz_localize(None)
    tm_clean["posting_date_clean"]   = tm_clean["posting_date_parsed"].dt.date
    tm_clean["posting_year_month"]   = (
        tm_clean["posting_date_parsed"].dt.to_period("M").astype(str)
    )
    tm_clean = tm_clean.drop(columns=["posting_date_parsed"])

    # Coverage stats
    src_counts = tm_clean["source"].value_counts()
    total_geo  = len(geo)

    date_type_counts = geo["date_source_type"].value_counts().to_dict()
    pct_true = 100 * mask_true.sum() / total_geo

    stats = {
        "total_geo_records":        total_geo,
        "date_source_type_counts":  date_type_counts,
        "true_posting_date_n":      int(mask_true.sum()),
        "true_posting_date_pct":    round(pct_true, 1),
        "time_panel_include":       pct_true >= 20,
        "source_breakdown":         src_counts.to_dict(),
        "date_span_months":         (
            tm_clean["posting_year_month"].nunique()
            if not tm_clean.empty else 0
        ),
    }
    return geo, tm_clean, stats


# ══════════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    print("=" * 60)
    print("Applying v2 targeted data fixes")
    print("=" * 60)

    # Load
    print("\n[load] reading analysis datasets …")
    geo = pd.read_csv(GEO_IN,  low_memory=False)
    sal = pd.read_csv(SAL_IN,  low_memory=False)
    print(f"  geography : {len(geo):,} records")
    print(f"  salary    : {len(sal):,} records")

    # ── Fix 1: regions ────────────────────────────────────────────────────────
    print("\n[fix1] Region normalisation …")
    geo, r1_stats = fix_regions(geo)
    print(f"  Records changed: {r1_stats['records_changed']}")
    print("  After:")
    for region, n in sorted(geo["continent_region"].value_counts().items(),
                             key=lambda x: -x[1]):
        delta = r1_stats["after"].get(region, 0) - r1_stats["before"].get(region, 0)
        marker = f"  ({delta:+d})" if delta != 0 else ""
        print(f"    {region:<20}: {n:,}{marker}")

    # Also apply region fix to salary dataset (which has continent_region)
    if "continent_region" in sal.columns:
        sal, _ = fix_regions(sal.copy())

    # ── Fix 2: salary ─────────────────────────────────────────────────────────
    print("\n[fix2] Salary cleaning …")
    sal, r2_stats = fix_salary(sal)
    print(f"  Records with salary_min before : {r2_stats['records_with_before']:,}")
    print(f"  Records nulled (bad patterns)  : {r2_stats['records_nulled']:,}")
    print(f"  Records reparsed (EU decimal)  : {r2_stats['records_reparsed']:,}")
    print(f"  Records with salary_min after  : {r2_stats['records_with_after']:,}")
    if r2_stats["salary_min_median_after"]:
        print(f"  salary_min_v2 median  : {r2_stats['salary_min_median_after']:,.0f}")
        print(f"  salary_min_v2 mean    : {r2_stats['salary_min_mean_after']:,.0f}")
        print(f"  salary_min_v2 max     : {r2_stats['salary_min_max_after']:,.0f}")

    # ── Fix 3: date source type ───────────────────────────────────────────────
    print("\n[fix3] Date source classification …")
    geo, tm_clean, r3_stats = fix_dates(geo)
    print("  date_source_type counts:")
    for dt, n in r3_stats["date_source_type_counts"].items():
        print(f"    {dt:<20}: {n:,}")
    print(f"  True posting_date records: {r3_stats['true_posting_date_n']:,} "
          f"({r3_stats['true_posting_date_pct']:.1f}% of postdoc-equiv.)")
    print(f"  Time panel include? : {'YES' if r3_stats['time_panel_include'] else 'NO (< 20%)'}")
    print(f"  Source breakdown (time_clean):")
    for src, n in r3_stats["source_breakdown"].items():
        print(f"    {src:<35}: {n:,}")
    print(f"  Months covered: {r3_stats['date_span_months']}")
    if not tm_clean.empty and "posting_year_month" in tm_clean.columns:
        mo_dist = tm_clean["posting_year_month"].value_counts().sort_index()
        print("  Monthly distribution:")
        for mo, n in mo_dist.items():
            print(f"    {mo}: {n:,}")

    # ── Save ──────────────────────────────────────────────────────────────────
    print("\n[save] writing cleaned datasets …")
    geo.to_csv(GEO_OUT,  index=False)
    print(f"  → {GEO_OUT.name}  ({len(geo):,} records)")
    sal.to_csv(SAL_OUT,  index=False)
    print(f"  → {SAL_OUT.name}  ({len(sal):,} records)")
    tm_clean.to_csv(TIME_OUT, index=False)
    print(f"  → {TIME_OUT.name}  ({len(tm_clean):,} records)")

    print("\n[apply_v2_fixes] done.")
    return r3_stats   # used by downstream scripts


if __name__ == "__main__":
    main()
