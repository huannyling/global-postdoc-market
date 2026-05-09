"""
Build analysis-ready subsets from postdoc_jobs_master_real_v2.csv.

Outputs:
  data_processed/analysis_geography.csv          — all valid sources incl. LinkedIn
  data_processed/analysis_salary_transparency.csv — no LinkedIn, sources with salary access
  data_processed/analysis_full_text.csv           — records with usable full_text
  data_processed/analysis_time.csv                — records with valid posting_date
"""
from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT      = Path(__file__).resolve().parents[1]
MASTER_V2 = ROOT / "data_processed" / "postdoc_jobs_master_real_v2.csv"
OUT_DIR   = ROOT / "data_processed"

# Sources explicitly excluded from salary analysis (no salary access by design)
_NO_SALARY_SOURCES = {"linkedin_jobs"}

# Minimum full_text length to be considered "usable"
_MIN_FULLTEXT_LEN = 100

# Earliest plausible posting date
_DATE_MIN = pd.Timestamp("2020-01-01")
_DATE_MAX = pd.Timestamp("2027-01-01")


def _classify_title(title: str) -> str:
    """Minimal position-type classifier (mirrors classify_position_types.py logic)."""
    import re
    t = str(title).lower()
    if re.search(
        r"\bpostdoc\b|\bpostdoctoral\b|\bpost-doc\b|\bpost\s+doc\b"
        r"|\bpost-doctoral\b|\bpost\s+doctoral\b|博士后|博士後",
        t, re.IGNORECASE,
    ):
        return "postdoc"
    if re.search(
        r"\bassistant\s+professor\b|\bassociate\s+professor\b|\bprofessor\b"
        r"|\blecturer\b|\btenure\b|\bdean\b|\bchair\b",
        t, re.IGNORECASE,
    ):
        return "faculty"
    if re.search(
        r"\bresearch\s+fellow\b|\bresearch\s+associate\b|\bresearch\s+fellowship\b",
        t, re.IGNORECASE,
    ):
        return "research_fellow"
    return "other"


def _load_postdoc_v2() -> pd.DataFrame:
    """Load v2 master, ensure position_type, return postdoc+research_fellow only."""
    df = pd.read_csv(MASTER_V2, low_memory=False)
    print(f"[load] v2 master: {len(df):,} records × {df.shape[1]} columns")

    # Fill position_type for rows that don't have it
    if "position_type" not in df.columns:
        df["position_type"] = df["title"].apply(_classify_title)
    else:
        missing = df["position_type"].isna()
        if missing.any():
            df.loc[missing, "position_type"] = df.loc[missing, "title"].apply(_classify_title)

    mask = df["position_type"].isin(["postdoc", "research_fellow"])
    df_pd = df[mask].copy()
    print(f"[filter] postdoc+research_fellow: {len(df_pd):,} records")
    pt_counts = df_pd["position_type"].value_counts()
    for pt, n in pt_counts.items():
        print(f"  {pt:<20}: {n:,}")
    return df_pd


def build_geography(df: pd.DataFrame) -> pd.DataFrame:
    """All valid sources including LinkedIn — for geographic distribution analysis."""
    geo = df.copy()
    n_unknown = (geo["country"].isna() | (geo["country"] == "Unknown")).sum()
    print(f"\n[geography] {len(geo):,} records (all sources), {n_unknown:,} with unknown country")
    return geo


def build_salary_transparency(df: pd.DataFrame) -> pd.DataFrame:
    """Exclude LinkedIn and sources with no salary access."""
    sal = df[~df["source"].isin(_NO_SALARY_SOURCES)].copy()
    print(f"\n[salary] {len(sal):,} records after excluding {_NO_SALARY_SOURCES}")
    print("  Sources included:", sorted(sal["source"].unique()))

    # Salary coverage stats
    if "salary_text_listed_v2" in sal.columns:
        text_pct = 100 * sal["salary_text_listed_v2"].mean()
        print(f"  salary_text_listed_v2 coverage  : {text_pct:.1f}%")
    if "salary_numeric_extracted_v2" in sal.columns:
        num_pct = 100 * sal["salary_numeric_extracted_v2"].mean()
        print(f"  salary_numeric_extracted_v2 rate: {num_pct:.1f}%")
    return sal


def build_full_text(df: pd.DataFrame) -> pd.DataFrame:
    """Records with usable full_text (not null/Unknown, length ≥ MIN_FULLTEXT_LEN)."""
    if "full_text" not in df.columns:
        print("[full_text] column missing — returning empty")
        return df.head(0)

    mask = (
        df["full_text"].notna()
        & ~df["full_text"].astype(str).str.strip().str.lower().isin(["unknown", "nan", "none", ""])
        & (df["full_text"].astype(str).str.len() >= _MIN_FULLTEXT_LEN)
    )
    ft = df[mask].copy()
    print(f"\n[full_text] {len(ft):,} records with usable full_text "
          f"(≥{_MIN_FULLTEXT_LEN} chars, {100*len(ft)/len(df):.1f}% of postdoc-equiv.)")
    src_counts = ft["source"].value_counts()
    for src, n in src_counts.items():
        total_src = (df["source"] == src).sum()
        print(f"  {src:<35}: {n:,} / {total_src:,} ({100*n/total_src:.0f}%)")
    return ft


def build_time(df: pd.DataFrame) -> pd.DataFrame:
    """Records with valid posting_date (parseable, within plausible range)."""
    if "posting_date" not in df.columns:
        print("[time] posting_date column missing — returning empty")
        return df.head(0)

    tmp = df.copy()
    tmp["posting_date_parsed"] = pd.to_datetime(tmp["posting_date"], errors="coerce", utc=True)
    tmp["posting_date_parsed"] = tmp["posting_date_parsed"].dt.tz_localize(None)

    valid_mask = (
        tmp["posting_date_parsed"].notna()
        & (tmp["posting_date_parsed"] >= _DATE_MIN)
        & (tmp["posting_date_parsed"] <= _DATE_MAX)
    )
    tm = tmp[valid_mask].copy()
    tm["posting_date_clean"] = tm["posting_date_parsed"].dt.date
    tm["posting_year_month"]  = tm["posting_date_parsed"].dt.to_period("M").astype(str)
    tm = tm.drop(columns=["posting_date_parsed"])

    print(f"\n[time] {len(tm):,} records with valid posting_date "
          f"({100*len(tm)/len(df):.1f}% of postdoc-equiv.)")
    src_counts = tm["source"].value_counts()
    for src, n in src_counts.items():
        total_src = (df["source"] == src).sum()
        print(f"  {src:<35}: {n:,} / {total_src:,} ({100*n/total_src:.0f}%)")
    return tm


def main() -> None:
    df = _load_postdoc_v2()

    # --- geography ---
    geo = build_geography(df)
    geo.to_csv(OUT_DIR / "analysis_geography.csv", index=False)
    print(f"  → saved analysis_geography.csv  ({len(geo):,} records)")

    # --- salary transparency ---
    sal = build_salary_transparency(df)
    sal.to_csv(OUT_DIR / "analysis_salary_transparency.csv", index=False)
    print(f"  → saved analysis_salary_transparency.csv  ({len(sal):,} records)")

    # --- full text ---
    ft = build_full_text(df)
    ft.to_csv(OUT_DIR / "analysis_full_text.csv", index=False)
    print(f"  → saved analysis_full_text.csv  ({len(ft):,} records)")

    # --- time ---
    tm = build_time(df)
    tm.to_csv(OUT_DIR / "analysis_time.csv", index=False)
    print(f"  → saved analysis_time.csv  ({len(tm):,} records)")

    print("\n[build_analysis_datasets] done.")


if __name__ == "__main__":
    main()
