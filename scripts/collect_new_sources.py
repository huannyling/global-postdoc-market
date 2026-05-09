"""
Collect new postdoc data from fixed/expanded scrapers and merge into master CSV.

New/fixed sources:
  euraxess      — EuraxessScraperV2    (detail-page enrichment: full_text, contract_type, city)
  the_unijobs   — TheUnijobsScraperV2  (detail-page enrichment: posting_date via og meta)
  workday       — WorkdayPlaywrightScraper (16 North American universities)
  indeed_ca     — IndeedCaPlaywrightScraper (stealth Playwright, Canada only)
  china_postdoc — static HTML (5 Chinese universities) + ChinaPostdocNetScraper (Playwright)

Usage:
  # Full run (all sources):
  python -m scripts.collect_new_sources

  # Pilot run (small page limits, no Playwright):
  python -m scripts.collect_new_sources --pilot

  # Select sources:
  python -m scripts.collect_new_sources --sources euraxess,the_unijobs

  # Dry-run: show what would run without scraping:
  python -m scripts.collect_new_sources --dry-run

Output:
  data_raw/new_sources/<source>_<date>.csv       — raw per-source output
  data_processed/postdoc_jobs_master_real_v2.csv — updated master
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path
import warnings

import pandas as pd

# ── Paths ──────────────────────────────────────────────────────────────────────
ROOT       = Path(__file__).resolve().parents[1]
DATA_RAW   = ROOT / "data_raw" / "new_sources"
DATA_PROC  = ROOT / "data_processed"
MASTER_IN  = DATA_PROC / "postdoc_jobs_master_real_salary_fixed.csv"
MASTER_OUT = DATA_PROC / "postdoc_jobs_master_real_v2.csv"

DATA_RAW.mkdir(parents=True, exist_ok=True)

TODAY = datetime.utcnow().strftime("%Y-%m-%d")

# ── Core columns that must exist in every new record ──────────────────────────
_CORE_COLS = [
    "source", "source_type", "scrape_date", "posting_date", "year",
    "title", "institution", "city", "country", "region", "continent_region",
    "url", "full_text", "salary_text", "salary_raw", "salary_min", "salary_max",
    "salary_currency", "salary_period", "salary_listed",
    "contract_length_months", "contract_type",
    "benefits_mentioned", "visa_support_mentioned",
]


# ══════════════════════════════════════════════════════════════════════════════
# Individual source runners
# ══════════════════════════════════════════════════════════════════════════════

def _run_euraxess(pilot: bool) -> pd.DataFrame:
    from scripts.scrapers.euraxess_v2 import EuraxessScraperV2
    scraper = EuraxessScraperV2()
    max_pages = 5 if pilot else 120
    print(f"\n[collect] EURAXESS v2  (max_pages={max_pages})")
    return scraper.scrape(max_pages=max_pages, fetch_detail=True)


def _run_the_unijobs(pilot: bool) -> pd.DataFrame:
    from scripts.scrapers.the_unijobs_v2 import TheUnijobsScraperV2
    scraper = TheUnijobsScraperV2()
    max_pages = 3 if pilot else 70
    print(f"\n[collect] THE Unijobs v2  (max_pages={max_pages})")
    return scraper.scrape(max_pages=max_pages, fetch_detail=True)


def _run_workday(pilot: bool) -> pd.DataFrame:
    from scripts.scrapers.playwright.workday_playwright import WorkdayPlaywrightScraper
    print("\n[collect] Workday (16 universities, Playwright)")
    scraper = WorkdayPlaywrightScraper()
    return scraper.scrape_sync()


def _run_indeed_ca(pilot: bool) -> pd.DataFrame:
    from scripts.scrapers.playwright.indeed_ca_playwright import IndeedCaPlaywrightScraper
    print("\n[collect] Indeed Canada (Playwright)")
    scraper = IndeedCaPlaywrightScraper()
    return scraper.scrape_sync()


def _run_china_postdoc(pilot: bool) -> pd.DataFrame:
    from scripts.scrapers.china_postdoc import (
        scrape_chinese_universities,
        ChinaPostdocNetScraper,
    )
    print("\n[collect] Chinese universities (static HTML)")
    df_univ = scrape_chinese_universities()

    print("\n[collect] 中国博士后网 (Playwright)")
    try:
        scraper = ChinaPostdocNetScraper()
        df_net  = scraper.scrape_sync()
    except Exception as exc:
        print(f"  [china_postdoc_net] skipped: {exc}")
        df_net = pd.DataFrame()

    parts = [p for p in [df_univ, df_net] if not p.empty]
    return pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()


# Source registry: name → (runner_fn, requires_playwright)
_SOURCES: dict[str, tuple] = {
    "euraxess":     (_run_euraxess,     False),
    "the_unijobs":  (_run_the_unijobs,  False),
    "workday":      (_run_workday,      True),
    "indeed_ca":    (_run_indeed_ca,    True),
    "china_postdoc":(_run_china_postdoc,False),  # static part + optional Playwright
}


# ══════════════════════════════════════════════════════════════════════════════
# Post-processing helpers
# ══════════════════════════════════════════════════════════════════════════════

def _ensure_core_cols(df: pd.DataFrame) -> pd.DataFrame:
    """Add any missing core columns as NaN."""
    for col in _CORE_COLS:
        if col not in df.columns:
            df[col] = None
    return df


def _apply_position_type(df: pd.DataFrame) -> pd.DataFrame:
    """Classify position_type for records that don't already have it."""
    from scripts.classify_position_types import classify_title
    if "position_type" not in df.columns:
        df["position_type"] = df["title"].apply(classify_title)
    else:
        mask = df["position_type"].isna()
        df.loc[mask, "position_type"] = df.loc[mask, "title"].apply(classify_title)
    return df


def _apply_salary_extraction(df: pd.DataFrame) -> pd.DataFrame:
    """Run salary extraction on records that don't have v2 salary columns yet."""
    from scripts.salary_extraction_fix import run_extraction
    cols_v2 = ["salary_text_listed_v2", "salary_numeric_extracted_v2",
               "salary_min_v2", "salary_max_v2", "salary_currency_v2",
               "salary_period_v2", "salary_snippet_v2"]
    if not any(c in df.columns for c in cols_v2):
        df = run_extraction(df)
    else:
        mask = df["salary_text_listed_v2"].isna()
        if mask.any():
            new_rows = run_extraction(df[mask].copy())
            for col in cols_v2:
                if col in new_rows.columns:
                    df.loc[mask, col] = new_rows[col].values
    return df


def _dedup(existing: pd.DataFrame, new: pd.DataFrame) -> pd.DataFrame:
    """
    Deduplicate new records against the existing master.

    Strategy (in priority order):
      1. Exact URL match — drop if url already in master
      2. Exact (title + institution) match — drop if combo already in master
    Returns only the truly new rows (to be appended).
    """
    if new.empty:
        return new

    # Normalise for comparison
    ex_urls     = set(existing["url"].dropna().str.strip().str.lower())
    ex_ti       = set(
        (existing["title"].fillna("").str.strip().str.lower()
         + "||"
         + existing["institution"].fillna("").str.strip().str.lower()).tolist()
    )

    def _is_new(row) -> bool:
        url = str(row.get("url") or "").strip().lower()
        if url and url in ex_urls:
            return False
        ti = (
            str(row.get("title") or "").strip().lower()
            + "||"
            + str(row.get("institution") or "").strip().lower()
        )
        if ti != "||" and ti in ex_ti:
            return False
        return True

    mask    = new.apply(_is_new, axis=1)
    n_dupes = (~mask).sum()
    print(f"  [dedup] {n_dupes} duplicates removed, {mask.sum()} new records kept")
    return new[mask].copy()


# ══════════════════════════════════════════════════════════════════════════════
# Main
# ══════════════════════════════════════════════════════════════════════════════

def main() -> None:
    parser = argparse.ArgumentParser(description="Collect new postdoc sources and merge into master.")
    parser.add_argument("--pilot",   action="store_true", help="Small page limits for testing")
    parser.add_argument("--dry-run", action="store_true", help="Show config; do not scrape")
    parser.add_argument("--sources", default="all",
                        help="Comma-separated source names (default: all). "
                             f"Available: {','.join(_SOURCES)}")
    parser.add_argument("--no-playwright", action="store_true",
                        help="Skip sources that require Playwright")
    parser.add_argument("--skip-salary", action="store_true",
                        help="Skip salary extraction step (faster)")
    args = parser.parse_args()

    # ── Determine which sources to run ────────────────────────────────────────
    if args.sources == "all":
        selected = list(_SOURCES.keys())
    else:
        selected = [s.strip() for s in args.sources.split(",")]
        unknown  = set(selected) - set(_SOURCES)
        if unknown:
            print(f"ERROR: unknown sources: {unknown}")
            sys.exit(1)

    if args.no_playwright:
        selected = [s for s in selected if not _SOURCES[s][1]]

    print("=" * 60)
    print("Postdoc Data Collection — New Sources")
    print(f"  Date   : {TODAY}")
    print(f"  Pilot  : {args.pilot}")
    print(f"  Sources: {', '.join(selected)}")
    print("=" * 60)

    if args.dry_run:
        print("[dry-run] exiting without scraping.")
        return

    # ── Load existing master ───────────────────────────────────────────────────
    print(f"\n[collect] Loading master: {MASTER_IN.name}")
    master = pd.read_csv(MASTER_IN, low_memory=False)
    print(f"  Master records: {len(master):,}")

    # ── Run scrapers ───────────────────────────────────────────────────────────
    all_new: list[pd.DataFrame] = []

    for source in selected:
        runner_fn, _requires_pw = _SOURCES[source]
        try:
            df = runner_fn(pilot=args.pilot)
            if df is None or df.empty:
                print(f"  [{source}] 0 records returned")
                continue

            df = _ensure_core_cols(df)

            # Save raw per-source output (dated + _full alias)
            raw_path  = DATA_RAW / f"{source}_{TODAY}.csv"
            full_path = DATA_RAW / f"{source}_full.csv"
            df.to_csv(raw_path,  index=False)
            df.to_csv(full_path, index=False)
            print(f"  [{source}] {len(df):,} records → {raw_path.name} + {full_path.name}")
            all_new.append(df)

        except Exception as exc:
            print(f"  [{source}] ERROR: {exc}")
            import traceback; traceback.print_exc()

    if not all_new:
        print("\n[collect] No new records collected — exiting.")
        return

    # ── Combine all new records ────────────────────────────────────────────────
    new_combined = pd.concat(all_new, ignore_index=True)
    print(f"\n[collect] New records before dedup: {len(new_combined):,}")

    # ── Deduplicate against existing master ───────────────────────────────────
    new_deduped = _dedup(master, new_combined)
    print(f"[collect] New records after dedup : {len(new_deduped):,}")

    if new_deduped.empty:
        print("[collect] Nothing new to add — master unchanged.")
        return

    # ── Apply position type classification ────────────────────────────────────
    print("\n[collect] Classifying position types …")
    new_deduped = _apply_position_type(new_deduped)
    pt_counts   = new_deduped["position_type"].value_counts()
    print("  Position type breakdown (new records):")
    for pt, n in pt_counts.items():
        print(f"    {pt:<20} : {n:4,}")

    # Filter to postdoc-equivalent only (postdoc + research_fellow)
    postdoc_mask = new_deduped["position_type"].isin(["postdoc", "research_fellow"])
    n_filtered   = (~postdoc_mask).sum()
    if n_filtered > 0:
        print(f"  [filter] dropping {n_filtered} non-postdoc records")
    new_deduped = new_deduped[postdoc_mask].copy()
    print(f"  → {len(new_deduped):,} postdoc-equivalent records to add")

    if new_deduped.empty:
        print("[collect] No postdoc-equivalent new records — master unchanged.")
        return

    # ── Apply salary extraction on new records ────────────────────────────────
    if not args.skip_salary:
        print("\n[collect] Extracting salaries from new records …")
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            new_deduped = _apply_salary_extraction(new_deduped)

    # ── Merge with master ─────────────────────────────────────────────────────
    print("\n[collect] Merging with master …")
    merged = pd.concat([master, new_deduped], ignore_index=True, sort=False)
    merged = merged.reset_index(drop=True)
    print(f"  Master before: {len(master):,}")
    print(f"  New added    : {len(new_deduped):,}")
    print(f"  Master after : {len(merged):,}")

    # ── Summary by source ─────────────────────────────────────────────────────
    print("\n  Records by source (final master):")
    for src, n in merged["source"].value_counts().items():
        n_old = master["source"].value_counts().get(src, 0)
        delta = n - n_old
        marker = f"  (+{delta})" if delta > 0 else ""
        print(f"    {src:<35} : {n:5,}{marker}")

    # ── Save output ───────────────────────────────────────────────────────────
    merged.to_csv(MASTER_OUT, index=False)
    print(f"\n[collect] Saved: {MASTER_OUT}")
    print("[collect] Done.")


if __name__ == "__main__":
    main()
