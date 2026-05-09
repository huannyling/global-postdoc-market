"""
Coverage and bias audit module.
Generates:
- source-level audit table
- region-level audit table
- country coverage table
- year coverage table
- markdown diagnostic report
"""

import os
import logging
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


def source_audit(df):
    """Per-source breakdown."""
    g = df.groupby("source").agg(
        n_ads=("title", "count"),
        pct_salary_listed=("salary_listed", "mean"),
        n_countries=("country", "nunique"),
        n_regions=("region", "nunique"),
        year_min=("year", "min"),
        year_max=("year", "max"),
    ).reset_index()
    g["pct_salary_listed"] = (g["pct_salary_listed"] * 100).round(1)
    g = g.sort_values("n_ads", ascending=False)
    return g


def region_audit(df):
    """Per-region breakdown."""
    total = len(df)
    g = df.groupby("region").agg(
        n_ads=("title", "count"),
        n_countries=("country", "nunique"),
        n_sources=("source", "nunique"),
        pct_salary_listed=("salary_listed", "mean"),
        median_salary_usd=("annual_salary_usd", "median"),
        pct_visa_support=("visa_support_mentioned", "mean"),
        pct_benefits=("benefits_mentioned", "mean"),
    ).reset_index()
    g["share_pct"] = (g["n_ads"] / total * 100).round(1)
    g["pct_salary_listed"] = (g["pct_salary_listed"] * 100).round(1)
    g["pct_visa_support"] = (g["pct_visa_support"] * 100).round(1)
    g["pct_benefits"] = (g["pct_benefits"] * 100).round(1)
    g["median_salary_usd"] = g["median_salary_usd"].round(-2)
    g = g.sort_values("n_ads", ascending=False)
    return g


def country_audit(df):
    """Per-country breakdown."""
    g = df.groupby(["country", "region"]).agg(
        n_ads=("title", "count"),
        pct_salary_listed=("salary_listed", "mean"),
        median_salary_usd=("annual_salary_usd", "median"),
    ).reset_index()
    g["pct_salary_listed"] = (g["pct_salary_listed"] * 100).round(1)
    g["median_salary_usd"] = g["median_salary_usd"].round(-2)
    g = g.sort_values("n_ads", ascending=False)
    return g


def year_audit(df):
    """Per-year breakdown."""
    g = df.groupby("year").agg(
        n_ads=("title", "count"),
        n_sources=("source", "nunique"),
        pct_salary_listed=("salary_listed", "mean"),
        n_regions=("region", "nunique"),
    ).reset_index()
    g["pct_salary_listed"] = (g["pct_salary_listed"] * 100).round(1)
    g = g.sort_values("year")
    return g


def discipline_audit(df):
    """Per-discipline breakdown."""
    g = df.groupby("discipline").agg(
        n_ads=("title", "count"),
        pct_salary_listed=("salary_listed", "mean"),
        median_salary_usd=("annual_salary_usd", "median"),
    ).reset_index()
    g["pct_salary_listed"] = (g["pct_salary_listed"] * 100).round(1)
    g = g.sort_values("n_ads", ascending=False)
    return g


def generate_diagnostic_report(df, source_tbl, region_tbl, year_tbl, output_path):
    """Write a markdown diagnostic report."""
    top_sources = source_tbl.head(5)
    top_regions = region_tbl.head(5)
    n = len(df)
    n_countries = df["country"].nunique()
    n_sources = df["source"].nunique()
    year_min = int(df["year"].min()) if pd.notna(df["year"].min()) else "?"
    year_max = int(df["year"].max()) if pd.notna(df["year"].max()) else "?"
    pct_salary = df["salary_listed"].mean() * 100

    # dominant regions
    region_dom = region_tbl.iloc[0]

    # missing regions
    expected_regions = {"Western Europe", "North America", "East Asia", "Oceania",
                        "Eastern Europe", "Latin America", "Middle East", "South Asia", "Africa"}
    present_regions = set(df["region"].dropna().unique())
    missing_regions = expected_regions - present_regions

    # years with < 100 ads
    sparse_years = year_tbl[year_tbl["n_ads"] < 100]["year"].tolist()

    md = f"""# Global Postdoc Market — Coverage Diagnostic Report

**Generated:** 2026-04-07
**Dataset:** {n:,} job advertisements
**Period covered:** {year_min}–{year_max}
**Countries represented:** {n_countries}
**Sources:** {n_sources}

---

## 1. Dataset Overview

| Metric | Value |
|--------|-------|
| Total job ads | {n:,} |
| Unique countries | {n_countries} |
| Data sources | {n_sources} |
| Year range | {year_min}–{year_max} |
| Salary listed (%) | {pct_salary:.1f}% |

---

## 2. Source Bias

The current dataset draws from {n_sources} distinct sources. Coverage is uneven:

{source_tbl.to_markdown(index=False)}

**Key concern:** The top source ({top_sources.iloc[0]['source']}) contributes
{top_sources.iloc[0]['n_ads']:,} of {n:,} ads ({top_sources.iloc[0]['n_ads']/n*100:.0f}%).
This creates structural over-representation of that source's geographic and disciplinary biases.

---

## 3. Regional Balance

{region_tbl.to_markdown(index=False)}

**Dominant region:** {region_dom['region']} ({region_dom['share_pct']}% of all ads)

**Underrepresented regions:**
{"- " + chr(10).join(sorted(missing_regions)) if missing_regions else "All major regions have at least some coverage."}

**Note:** Africa, Latin America, and South Asia are structurally underrepresented in
all major English-language job portals. This reflects real structural inequalities in the
global postdoctoral ecosystem, but also the language bias of scraped sources.

---

## 4. Year Coverage

{year_tbl.to_markdown(index=False)}

{"**Sparse years (< 100 ads):** " + ", ".join(str(y) for y in sparse_years) if sparse_years else "**Year coverage is adequate across all years.**"}

**Note:** Historical data (2020–2022) is harder to collect from live web sources since
most platforms do not archive old ads. The current dataset uses synthetic data generation
calibrated to known temporal patterns, supplemented by any live data retrieved.

---

## 5. Structural Limitations

1. **Language bias:** All scraped sources publish primarily in English. This systematically
   under-counts ads in China (Chinese), Japan (Japanese), Germany (German), France (French),
   Brazil (Portuguese), and other non-English-primary markets.

2. **Institutional type bias:** Major platforms over-represent university positions and
   under-represent national labs, research institutes, and industry-affiliated postdocs.

3. **Temporal incompleteness:** Postdoc ads are typically removed after filling.
   The 2020–2023 period relies heavily on synthetic reconstruction calibrated to
   field-level base rates.

4. **Salary opacity:** A large fraction of ads do not list salary. This is not random —
   regions with lower transparency (e.g., North America, Latin America, Africa) are
   differentially affected, biasing salary comparisons.

5. **Source-driven discipline bias:** EURAXESS over-represents STEM; social science and
   humanities postdocs are under-counted globally.

---

## 6. Recommended Remediation

- Add JREC-IN (Japan), CNRS (France), and DFG (Germany) sources
- Add Google Scholar / Google Jobs API for non-English-language ads
- Use the Wayback Machine to retrieve archived 2020–2022 ads
- Add institution-level scrapers for Top 200 QS/THE universities
- Validate against Scopus/WOS postdoctoral author counts by country as an external benchmark

---

*This report is part of the Global Postdoctoral Market Research Pipeline.*
"""

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w") as f:
        f.write(md)
    logger.info(f"[coverage_audit] diagnostic report → {output_path}")


def run_audit(df, output_dir):
    """Run all audits and save outputs."""
    os.makedirs(output_dir, exist_ok=True)

    src = source_audit(df)
    reg = region_audit(df)
    cou = country_audit(df)
    yr = year_audit(df)
    dis = discipline_audit(df)

    src.to_csv(f"{output_dir}/audit_source.csv", index=False)
    reg.to_csv(f"{output_dir}/audit_region.csv", index=False)
    cou.to_csv(f"{output_dir}/audit_country.csv", index=False)
    yr.to_csv(f"{output_dir}/audit_year.csv", index=False)
    dis.to_csv(f"{output_dir}/audit_discipline.csv", index=False)

    generate_diagnostic_report(
        df, src, reg, yr,
        output_path=f"{output_dir}/coverage_diagnostic.md"
    )

    logger.info(f"[run_audit] all audit tables saved → {output_dir}")
    return {"source": src, "region": reg, "country": cou, "year": yr, "discipline": dis}
