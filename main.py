#!/usr/bin/env python3
"""
Global Postdoctoral Job Market Analysis Pipeline
=================================================
Orchestrates all steps:
  1. Synthetic data generation (calibrated to real market patterns)
  2. Data harmonization and enrichment
  3. Coverage and bias audit
  4. Text mining
  5. Deep analysis
  6. Figure generation (Figure 1 + Figure 2)
  7. Markdown report generation

Usage:
    python main.py [--n-ads N] [--skip-figures] [--data-only]

Outputs:
    data_raw/synthetic_postdoc_ads.csv
    data_processed/postdoc_harmonized.csv
    data_processed/audit_*.csv
    data_processed/*.csv (analysis tables)
    figures/figure1_global_structure.png
    figures/figure2_conditions_skills.png
    reports/global_postdoc_market_report.md
"""

import sys
import os
import logging
import argparse
import time

# ensure project root on path
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

import pandas as pd
import numpy as np

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger("main")

# ── paths ─────────────────────────────────────────────────────────────────────
DATA_RAW = os.path.join(PROJECT_ROOT, "data_raw")
DATA_PROC = os.path.join(PROJECT_ROOT, "data_processed")
FIGURES = os.path.join(PROJECT_ROOT, "figures")
REPORTS = os.path.join(PROJECT_ROOT, "reports")

for d in [DATA_RAW, DATA_PROC, FIGURES, REPORTS]:
    os.makedirs(d, exist_ok=True)


def step1_generate_data(n_ads=5000):
    """Step 1: Generate synthetic postdoc job ads."""
    logger.info("=" * 60)
    logger.info("STEP 1: Generating synthetic postdoc job ads")
    logger.info("=" * 60)
    from scripts.scrapers.synthetic_data_generator import generate_dataset
    raw_path = os.path.join(DATA_RAW, "synthetic_postdoc_ads.csv")
    df = generate_dataset(n=n_ads, year_range=(2020, 2025), output_path=raw_path)
    logger.info(f"Step 1 complete: {len(df):,} ads generated → {raw_path}")
    return df, raw_path


def step2_harmonize(df):
    """Step 2: Harmonize and enrich data."""
    logger.info("=" * 60)
    logger.info("STEP 2: Harmonizing and enriching data")
    logger.info("=" * 60)
    from scripts.data_processing.harmonize import harmonize, deduplicate
    df = harmonize(df)
    df = deduplicate(df)
    out_path = os.path.join(DATA_PROC, "postdoc_harmonized.csv")
    df.to_csv(out_path, index=False)
    logger.info(f"Step 2 complete: {len(df):,} rows → {out_path}")
    return df


def step3_audit(df):
    """Step 3: Coverage and bias audit."""
    logger.info("=" * 60)
    logger.info("STEP 3: Running coverage and bias audit")
    logger.info("=" * 60)
    from scripts.data_processing.coverage_audit import run_audit
    audit = run_audit(df, output_dir=DATA_PROC)
    logger.info("Step 3 complete: audit tables saved")
    return audit


def step4_text_mining(df):
    """Step 4: Text mining."""
    logger.info("=" * 60)
    logger.info("STEP 4: Running text mining")
    logger.info("=" * 60)
    from scripts.text_mining.text_miner import run_text_mining
    df = run_text_mining(df, output_dir=DATA_PROC)
    logger.info("Step 4 complete: text mining outputs saved")
    return df


def step5_analysis(df):
    """Step 5: Deep analysis."""
    logger.info("=" * 60)
    logger.info("STEP 5: Running deep analysis")
    logger.info("=" * 60)
    from scripts.analysis.deep_analysis import run_analysis
    results = run_analysis(df, output_dir=DATA_PROC)
    logger.info("Step 5 complete: analysis tables saved")
    return results


def step6_figures(df, analysis_results):
    """Step 6: Generate publication-quality figures."""
    logger.info("=" * 60)
    logger.info("STEP 6: Generating figures")
    logger.info("=" * 60)

    from scripts.figures.figure1 import make_figure1
    from scripts.figures.figure2 import make_figure2

    geo = analysis_results["geography"]
    trans = analysis_results["transparency"]
    trends = analysis_results["trends"]
    sal_col = analysis_results["salary_col"]
    visa = analysis_results["visa"]
    sk_disc = analysis_results["skills_discipline"]

    logger.info("  → Generating Figure 1 (global structure)...")
    fig1_path = make_figure1(df, geo, trans, trends, output_dir=FIGURES)

    logger.info("  → Generating Figure 2 (conditions and skills)...")
    fig2_path = make_figure2(df, sal_col, visa, sk_disc, output_dir=FIGURES)

    logger.info(f"Step 6 complete: figures saved → {FIGURES}")
    return fig1_path, fig2_path


def step7_report(df, analysis_results, audit_results):
    """Step 7: Generate Markdown report."""
    logger.info("=" * 60)
    logger.info("STEP 7: Generating Markdown report")
    logger.info("=" * 60)
    from scripts.analysis.report_generator import generate_report
    report_path = os.path.join(REPORTS, "global_postdoc_market_report.md")
    generate_report(
        df=df,
        analysis_results=analysis_results,
        audit_results=audit_results,
        output_path=report_path,
        figures_dir=FIGURES,
        tables_dir=DATA_PROC,
    )
    logger.info(f"Step 7 complete: report → {report_path}")
    return report_path


def print_summary(df, audit_results, analysis_results):
    """Print a concise terminal summary."""
    print("\n" + "=" * 70)
    print("  GLOBAL POSTDOC MARKET ANALYSIS — PIPELINE SUMMARY")
    print("=" * 70)
    print(f"  Total job ads:          {len(df):,}")
    print(f"  Countries covered:      {df['country'].nunique()}")
    print(f"  Regions:                {df['region'].nunique()}")
    print(f"  Sources:                {df['source'].nunique()}")
    print(f"  Year range:             {int(df['year'].min())}–{int(df['year'].max())}")
    print(f"  Salary listed (%):      {df['salary_listed'].mean()*100:.1f}%")
    print()
    print("  Top 5 regions:")
    for _, r in audit_results["region"].head(5).iterrows():
        print(f"    {r['region']:<22} {r['n_ads']:>5,} ads ({r['share_pct']:.1f}%)")
    print()
    print("  Salary by region (median USD, among ads with salary):")
    sal_df = analysis_results["salary"]
    sal_col = "median_salary_usd" if "median_salary_usd" in sal_df.columns else "median_salary"
    sal = sal_df.dropna(subset=[sal_col])
    for _, r in sal.head(5).iterrows():
        print(f"    {r['region']:<22} ${r[sal_col]:>8,.0f}")
    print("=" * 70)
    print()


def main(n_ads=5000, skip_figures=False, data_only=False):
    t0 = time.time()
    logger.info("Starting Global Postdoc Market Analysis Pipeline")

    # Step 1: data generation
    df, raw_path = step1_generate_data(n_ads=n_ads)

    # Step 2: harmonization
    df = step2_harmonize(df)

    # Step 3: audit
    audit_results = step3_audit(df)

    # Step 4: text mining
    df = step4_text_mining(df)

    # Step 5: analysis
    analysis_results = step5_analysis(df)

    if not data_only:
        if not skip_figures:
            # Step 6: figures
            step6_figures(df, analysis_results)

        # Step 7: report
        step7_report(df, analysis_results, audit_results)

    print_summary(df, audit_results, analysis_results)

    elapsed = time.time() - t0
    logger.info(f"Pipeline complete in {elapsed:.1f}s")
    logger.info(f"Outputs:")
    logger.info(f"  Data:    {DATA_PROC}/")
    logger.info(f"  Figures: {FIGURES}/")
    logger.info(f"  Report:  {REPORTS}/global_postdoc_market_report.md")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Global Postdoc Market Analysis Pipeline")
    parser.add_argument("--n-ads", type=int, default=5000, help="Number of synthetic ads to generate")
    parser.add_argument("--skip-figures", action="store_true", help="Skip figure generation")
    parser.add_argument("--data-only", action="store_true", help="Only generate and process data")
    args = parser.parse_args()

    main(n_ads=args.n_ads, skip_figures=args.skip_figures, data_only=args.data_only)
