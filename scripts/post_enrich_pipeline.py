"""
Post-enrichment pipeline: update LinkedIn salary flags from enriched full-text,
rebuild analysis datasets (now including LinkedIn in salary), and regenerate figures.

Run AFTER enrich_linkedin_details.py completes:
    python -m scripts.post_enrich_pipeline

What this does:
  1. Load postdoc_jobs_master_real_v2_enriched.csv
  2. Recompute salary_text_listed_v2 and salary_numeric_extracted_v2 for LinkedIn
     records where salary_raw was recovered from detail pages
  3. Rebuild analysis_salary_transparency.csv to include LinkedIn
     (Figure 1C regional analysis still excludes LinkedIn; Figure 2C now shows all sources)
  4. Re-run apply_v2_fixes  → analysis_salary_clean.csv (unchanged logic)
  5. Re-run make_v2_cleaned_figures  → updated figures
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT     = Path(__file__).resolve().parents[1]
PROC_DIR = ROOT / "data_processed"

MASTER_ENRICHED = PROC_DIR / "postdoc_jobs_master_real_v2_enriched.csv"
MASTER_FINAL    = PROC_DIR / "postdoc_jobs_master_real_v2_final.csv"

_EMPTY_VALUES = {"", "none", "nan", "unknown", "n/a"}

# Regex: salary_raw contains a parseable numeric salary
_NUMERIC_SALARY_RE = re.compile(
    r"(?:"
    r"[\$€£¥₩₹][\s]?[\d][\d,. ]{0,15}"   # currency symbol followed by digits
    r"|[\d][\d,. ]{2,12}\s*(?:USD|EUR|GBP|CHF|CAD|AUD|SEK|NOK|DKK|SGD|HKD|NZD)"  # digits + currency code
    r"|(?:per\s+an(?:num|num)|annually|per\s+year|/year|p\.?a\.?)\b.*?[\d]{3}"  # annual period with digits
    r")",
    re.IGNORECASE,
)

# Simpler check: does salary_raw mention a number that looks like a salary amount?
_SALARY_AMOUNT_RE = re.compile(
    r"(?:[\$€£¥₩₹]|USD|EUR|GBP|CHF|CAD|AUD|SGD|HKD)[\s]?[\d,]{4,}",
    re.IGNORECASE,
)


def _has_real_value(s) -> bool:
    """True if s is a non-empty, non-placeholder string value."""
    if s is None or (isinstance(s, float) and np.isnan(s)):
        return False
    return str(s).strip().lower() not in _EMPTY_VALUES


def _is_numeric_salary(salary_raw: str) -> bool:
    """True if salary_raw contains a parseable currency+number."""
    return bool(_SALARY_AMOUNT_RE.search(salary_raw))


def update_linkedin_salary_flags(df: pd.DataFrame) -> pd.DataFrame:
    """
    For LinkedIn records with enriched salary_raw, set salary_text_listed_v2
    and salary_numeric_extracted_v2 flags.
    """
    li_mask = df["source"] == "linkedin_jobs"
    n_li = li_mask.sum()
    print(f"[salary_flags] LinkedIn records: {n_li:,}")

    updated_text = 0
    updated_numeric = 0

    for idx in df[li_mask].index:
        raw = df.at[idx, "salary_raw"]
        if _has_real_value(raw):
            raw_str = str(raw).strip()
            # salary text flag
            if not df.at[idx, "salary_text_listed_v2"]:
                df.at[idx, "salary_text_listed_v2"] = True
                updated_text += 1
            # numeric salary flag
            if _is_numeric_salary(raw_str) and not df.at[idx, "salary_numeric_extracted_v2"]:
                df.at[idx, "salary_numeric_extracted_v2"] = True
                updated_numeric += 1

    print(f"[salary_flags] salary_text_listed_v2 updated: {updated_text:,} ({100*updated_text/n_li:.1f}%)")
    print(f"[salary_flags] salary_numeric_extracted_v2 updated: {updated_numeric:,} ({100*updated_numeric/n_li:.1f}%)")
    return df


def rebuild_salary_transparency(df_all: pd.DataFrame) -> pd.DataFrame:
    """
    Rebuild analysis_salary_transparency.csv to include LinkedIn.
    (Previously LinkedIn was excluded because it had 0% salary; now it has real data.)
    """
    # Include all sources — LinkedIn's salary flags are now set from enriched data
    sal = df_all.copy()
    print(f"\n[salary_build] All sources included: {sal['source'].value_counts().to_dict()}")
    return sal


def rebuild_analysis_datasets(df: pd.DataFrame) -> None:
    """Rebuild all four analysis CSVs from the updated master, including LinkedIn in salary."""
    from scripts.build_analysis_datasets import (
        build_geography,
        build_full_text,
        build_time,
    )

    # Geography — unchanged
    geo = build_geography(df)
    geo.to_csv(PROC_DIR / "analysis_geography.csv", index=False)
    print(f"  → analysis_geography.csv ({len(geo):,} records)")

    # Salary — NOW includes LinkedIn
    sal = rebuild_salary_transparency(df)
    sal.to_csv(PROC_DIR / "analysis_salary_transparency.csv", index=False)
    print(f"  → analysis_salary_transparency.csv ({len(sal):,} records, LinkedIn included)")

    # Full text — LinkedIn records now have full_text, so more will qualify
    ft = build_full_text(df)
    ft.to_csv(PROC_DIR / "analysis_full_text.csv", index=False)
    print(f"  → analysis_full_text.csv ({len(ft):,} records)")

    # Time — unchanged (LinkedIn still uses scrape date)
    tm = build_time(df)
    tm.to_csv(PROC_DIR / "analysis_time.csv", index=False)
    print(f"  → analysis_time.csv ({len(tm):,} records)")


def _run(cmd: list[str]) -> None:
    print(f"\n[run] {' '.join(cmd)}")
    result = subprocess.run(cmd, cwd=str(ROOT))
    if result.returncode != 0:
        print(f"[error] command exited with code {result.returncode}")
        sys.exit(result.returncode)


def main() -> None:
    # ── Step 0: check enriched master exists ─────────────────────────────────
    if not MASTER_ENRICHED.exists():
        print(f"[error] enriched master not found: {MASTER_ENRICHED}")
        print("  Run: python -m scripts.enrich_linkedin_details")
        sys.exit(1)

    print(f"[post_enrich] loading enriched master: {MASTER_ENRICHED.name}")
    df = pd.read_csv(MASTER_ENRICHED, low_memory=False)
    print(f"[post_enrich] {len(df):,} total records × {df.shape[1]} columns")

    # Filter to postdoc-equivalent
    from scripts.build_analysis_datasets import _load_postdoc_v2, _classify_title
    if "position_type" not in df.columns:
        df["position_type"] = df["title"].apply(_classify_title)
    else:
        missing = df["position_type"].isna()
        if missing.any():
            df.loc[missing, "position_type"] = df.loc[missing, "title"].apply(_classify_title)
    df_pd = df[df["position_type"].isin(["postdoc", "research_fellow"])].copy()
    print(f"[post_enrich] postdoc+research_fellow: {len(df_pd):,}")

    # ── Step 1: ensure required salary flag columns exist ─────────────────────
    for col in ["salary_text_listed_v2", "salary_numeric_extracted_v2"]:
        if col not in df_pd.columns:
            df_pd[col] = False
        df_pd[col] = df_pd[col].fillna(False).astype(bool)

    # ── Step 2: update LinkedIn salary flags from enriched salary_raw ─────────
    print("\n[post_enrich] Step 2: updating LinkedIn salary flags…")
    df_pd = update_linkedin_salary_flags(df_pd)

    # Sanity check
    li = df_pd[df_pd["source"] == "linkedin_jobs"]
    n_text  = li["salary_text_listed_v2"].sum()
    n_num   = li["salary_numeric_extracted_v2"].sum()
    n_ft    = (li["full_text"].notna() & ~li["full_text"].astype(str).str.strip().str.lower().isin(_EMPTY_VALUES) & li["full_text"].astype(str).str.len().gt(50)).sum()
    print(f"\n[sanity] LinkedIn after update:")
    print(f"  salary_text_listed_v2      : {n_text:,} / {len(li):,} ({100*n_text/len(li):.1f}%)")
    print(f"  salary_numeric_extracted_v2: {n_num:,} / {len(li):,} ({100*n_num/len(li):.1f}%)")
    print(f"  full_text (len>50)         : {n_ft:,} / {len(li):,} ({100*n_ft/len(li):.1f}%)")

    # ── Step 3: save final master for reference ───────────────────────────────
    print(f"\n[post_enrich] Step 3: saving final master → {MASTER_FINAL.name}")
    df_pd.to_csv(MASTER_FINAL, index=False)
    print(f"  saved {len(df_pd):,} postdoc-equiv records")

    # ── Step 4: rebuild analysis datasets ────────────────────────────────────
    print("\n[post_enrich] Step 4: rebuilding analysis datasets…")
    rebuild_analysis_datasets(df_pd)

    # ── Step 5: re-run apply_v2_fixes ─────────────────────────────────────────
    print("\n[post_enrich] Step 5: apply_v2_fixes…")
    _run([sys.executable, "-m", "scripts.apply_v2_fixes"])

    # ── Step 6: regenerate figures ────────────────────────────────────────────
    print("\n[post_enrich] Step 6: make_v2_cleaned_figures…")
    _run([sys.executable, "-m", "scripts.make_v2_cleaned_figures"])

    print("\n[post_enrich] done. Check figures/ for updated output.")


if __name__ == "__main__":
    main()
