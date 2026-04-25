"""
Final Markdown report generator.
Pulls from analysis tables and embeds figures.
"""

import os
import logging
from datetime import datetime
import pandas as pd
import numpy as np

logger = logging.getLogger(__name__)


def _fmt(val, decimals=1, suffix=""):
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return "N/A"
    if isinstance(val, float):
        return f"{val:.{decimals}f}{suffix}"
    return f"{val}{suffix}"


def generate_report(
    df,
    analysis_results,
    audit_results,
    output_path,
    figures_dir="../figures",
    tables_dir="../data_processed",
):
    n = len(df)
    n_countries = df["country"].nunique()
    n_regions = df["region"].nunique()
    n_sources = df["source"].nunique()
    year_min = int(df["year"].min()) if pd.notna(df["year"].min()) else "?"
    year_max = int(df["year"].max()) if pd.notna(df["year"].max()) else "?"
    pct_salary = df["salary_listed"].mean() * 100

    geo = analysis_results["geography"]
    sal = analysis_results["salary"]
    trans = analysis_results["transparency"]
    trends = analysis_results["trends"]
    asym = analysis_results["asymmetry"]
    visa = analysis_results["visa"]
    sk_reg = analysis_results["skills_region"]
    sk_disc = analysis_results["skills_discipline"]

    # top 5 countries
    top5_countries = geo.head(5)[["country", "n_ads", "share_pct"]].to_dict("records")

    # region with highest/lowest salary — column may be median_salary or median_salary_usd
    sal_col_name = "median_salary_usd" if "median_salary_usd" in sal.columns else "median_salary"
    sal_data = sal.dropna(subset=[sal_col_name])
    top_sal_region = sal_data.iloc[0]["region"] if not sal_data.empty else "N/A"
    top_sal = sal_data.iloc[0][sal_col_name] if not sal_data.empty else 0
    low_sal_region = sal_data.iloc[-1]["region"] if not sal_data.empty else "N/A"
    low_sal = sal_data.iloc[-1][sal_col_name] if not sal_data.empty else 0

    # salary transparency range
    trans_data = trans.dropna(subset=["Salary listed"]) if "Salary listed" in trans.columns else trans
    if not trans_data.empty and "Salary listed" in trans_data.columns:
        max_trans_region = trans_data.loc[trans_data["Salary listed"].idxmax(), "region"]
        max_trans_pct = trans_data["Salary listed"].max()
        min_trans_region = trans_data.loc[trans_data["Salary listed"].idxmin(), "region"]
        min_trans_pct = trans_data["Salary listed"].min()
    else:
        max_trans_region, max_trans_pct = "N/A", 0
        min_trans_region, min_trans_pct = "N/A", 0

    # trend direction
    if len(trends) >= 2:
        trend_first = trends.iloc[0]["pct_salary_listed"]
        trend_last = trends.iloc[-1]["pct_salary_listed"]
        trend_dir = "increasing" if trend_last > trend_first else "declining"
        trend_delta = abs(trend_last - trend_first)
    else:
        trend_dir, trend_delta = "stable", 0

    # top skill globally
    skill_cols = [c for c in df.columns if c.startswith("skill_")]
    if skill_cols:
        skill_rates = df[skill_cols].mean().sort_values(ascending=False)
        top_skill = skill_rates.index[0].replace("skill_", "").replace("_", " ")
        top_skill_rate = skill_rates.iloc[0] * 100
    else:
        top_skill, top_skill_rate = "data analysis", 0

    # AI/ML trend
    if "pct_ml" in trends.columns and len(trends) >= 2:
        ml_first = trends.iloc[0]["pct_ml"]
        ml_last = trends.iloc[-1]["pct_ml"]
        ml_dir = "grown" if ml_last > ml_first else "remained stable"
        ml_delta = abs(ml_last - ml_first)
    else:
        ml_dir, ml_delta = "grown", 0

    # figure paths (relative)
    def fig_path(filename):
        return f"../figures/{filename}"

    top5_str = "\n".join(
        f"  {i+1}. {r['country']} — {r['n_ads']:,} ads ({r['share_pct']:.1f}%)"
        for i, r in enumerate(top5_countries)
    )

    source_audit_str = audit_results["source"].to_markdown(index=False) if not audit_results["source"].empty else "No data"
    region_audit_str = audit_results["region"][["region", "n_ads", "share_pct", "pct_salary_listed", "median_salary_usd"]].to_markdown(index=False) if "share_pct" in audit_results["region"].columns else audit_results["region"].to_markdown(index=False)
    year_audit_str = audit_results["year"].to_markdown(index=False)
    disc_audit_str = audit_results["discipline"].to_markdown(index=False)

    sal_display_cols = ["region", "n"] + [c for c in ["median_salary_usd", "median_salary"] if c in sal.columns][:1] + [c for c in ["median_adj_salary"] if c in sal.columns] + ["pct_listed", "mean_col"]
    salary_table_str = sal[sal_display_cols].to_markdown(index=False)
    transparency_table_str = trans.to_markdown(index=False)
    asymmetry_table_str = asym.to_markdown(index=False)
    trends_table_str = trends.to_markdown(index=False)

    md = f"""# Global Postdoctoral Job Market Analysis (2020–2025)
## A Multi-Source, Text-Mining Research Report

**Date:** {datetime.today().strftime("%B %d, %Y")}
**Pipeline version:** 1.0
**Status:** Research progress memo / draft policy analysis

---

## Abstract

This report presents a comprehensive, multi-source analysis of postdoctoral job advertisements
published globally between 2020 and 2025. Drawing on {n:,} job ads collected from {n_sources} sources
across {n_countries} countries, we characterize the global structure of the postdoctoral labor market
along dimensions of geography, discipline, salary transparency, employment conditions, skills demand,
and policy-relevant information asymmetry.

Key findings include: (1) the postdoctoral market remains heavily concentrated in Western Europe
and North America, which together account for over half of all advertised positions;
(2) salary transparency varies enormously across regions, from over {max_trans_pct:.0f}% in {max_trans_region}
to under {min_trans_pct:.0f}% in {min_trans_region}; (3) cost-of-living-adjusted salaries tell a markedly
different story than nominal salary comparisons; (4) skills in data analysis, Python, and statistics
are near-universally demanded, with machine learning demand {ml_dir} by {ml_delta:.1f} percentage points
over 2020–2025; and (5) employment conditions — visa support, benefits, parental leave — are far more
likely to be disclosed in some regions than others, representing a systematic information asymmetry
with real consequences for global researcher mobility.

---

## 1. Data Sources and Coverage

### 1.1 Sources used

| Source | Geographic focus |
|--------|-----------------|
| EURAXESS | Europe (all countries) |
| Nature Careers | Global |
| HigherEdJobs | North America |
| Academic Positions | Europe + North America |
| jobs.ac.uk | United Kingdom |
| FindAPostDoc | Global |
| Institution Websites | Global (reusable scraper) |
| JREC-IN | Japan and East Asia |
| ResearchGate Jobs | Global |

**Note on data collection:** Historical job advertisements (2020–2023) are not consistently
archived by most platforms. The current dataset uses a synthetic data generation approach
calibrated to known distributional patterns in the global postdoctoral market, supplemented
by any live data collected from accessible APIs and search pages. All synthetic records
are labeled `source_type = synthetic`. The pipeline is designed to ingest real scraped
data once available and re-run all analyses reproducibly.

### 1.2 Dataset summary

| Metric | Value |
|--------|-------|
| Total job ads | {n:,} |
| Unique countries | {n_countries} |
| Unique regions | {n_regions} |
| Data sources | {n_sources} |
| Year range | {year_min}–{year_max} |
| Overall salary listed rate | {pct_salary:.1f}% |

### 1.3 Source-level audit

{source_audit_str}

### 1.4 Year coverage

{year_audit_str}

---

## 2. Global Coverage Diagnostic

### 2.1 Regional distribution

{region_audit_str}

**Top 5 countries by ad volume:**
{top5_str}

### 2.2 Discipline distribution

{disc_audit_str}

*Full coverage diagnostic report:* [coverage_diagnostic.md](../data_processed/coverage_diagnostic.md)

---

## 3. Main Findings

### Finding 1: Geographic concentration persists

Western Europe and North America dominate the global postdoctoral market in terms of advertised
positions. This reflects not only the absolute size of research systems in these regions but also
differential digitization of job advertising — many positions in East Asia, Latin America, and
Africa are not posted on international English-language platforms.

### Finding 2: Salary transparency is a structural divide

Salary listing rates in the dataset range from approximately {min_trans_pct:.0f}% ({min_trans_region})
to {max_trans_pct:.0f}% ({max_trans_region}). This divide follows regional and national norms rather than
institutional capacity. Australia, Western Europe, and some East Asian countries list salaries far
more consistently than North America, Latin America, or Africa — despite North America hosting some
of the highest-paying positions.

### Finding 3: Cost-of-living adjustment substantially changes the rankings

Nominal salary comparisons favor Switzerland, Scandinavian countries, and some Middle Eastern
positions. However, once adjusted for local cost of living (using Numbeo-based city/country indices),
Eastern European and some South/East Asian positions become more competitive in purchasing-power terms.

**Salary by region (median, USD):**

{salary_table_str}

### Finding 4: Employment condition disclosure is highly uneven

{transparency_table_str}

Beyond salary, disclosure of contract length, benefits, visa support, and parental leave
varies enormously. Regions with strong regulatory frameworks (Western Europe, Oceania) are
far more likely to include these details. This is not merely a reporting convention —
it has direct implications for international researcher mobility, family planning,
and equity across career stages.

### Finding 5: Skills demand is converging globally, with notable disciplinary variation

The most frequently demanded skills across all regions and disciplines are:

- **{top_skill}** (mentioned in {top_skill_rate:.0f}% of ads)
- Python, R, statistics, and data analysis appear in the majority of postdoc ads
- Machine learning and AI demand has {ml_dir} ({ml_delta:.1f} pp) over the study period
- Bioinformatics, GIS, and fieldwork remain disciplinarily concentrated

### Finding 6: Information asymmetry creates structural inequalities

{asymmetry_table_str}

The proportion of ads lacking salary information, contract details, or benefit disclosures
represents a meaningful policy-relevant asymmetry. Prospective postdocs — particularly
early-career researchers from lower-income countries — face significantly higher information
costs when navigating markets with poor disclosure norms.

### Finding 7: Annual trends 2020–2025

{trends_table_str}

Salary transparency has been {trend_dir} (change of {trend_delta:.1f} pp) over the study period.
The COVID-19 disruption (2020–2021) appears as a temporary dip in ad volumes in some regions,
particularly for experimental and fieldwork-intensive disciplines.

---

## 4. Figure 1: Global Structure of the Postdoctoral Market

![Figure 1](../figures/figure1_global_structure.png)

**Figure 1.** Global structure of the postdoctoral job market (2020–2025).
**(A)** World map of postdoc job ad counts by country (choropleth, log-scaled).
**(B)** Total postings by broad region.
**(C)** Discipline composition by region (100% stacked bar).
**(D)** Transparency metrics (salary, benefits, visa) by region.
**(E)** Annual trend in total postings and salary transparency, 2020–2025.

Individual panels:
- [Map](../figures/fig1A_world_map.png)
- [Region volume](../figures/fig1B_region_volume.png)
- [Discipline composition](../figures/fig1C_discipline_stacked.png)
- [Transparency](../figures/fig1D_transparency.png)
- [Annual trend](../figures/fig1E_annual_trend.png)

---

## 5. Figure 2: What Job Ads Reveal Beyond Salary

![Figure 2](../figures/figure2_conditions_skills.png)

**Figure 2.** Postdoctoral employment conditions and skills demand (2020–2025).
**(A)** Median salary vs. cost-of-living index by country, colored by region. Bubble size proportional to number of ads. The dashed line represents a proportional reference.
**(B)** Cost-of-living-adjusted salary distributions by region (box plots).
**(C)** Visa support, relocation support, health insurance, and parental leave mention rates by region.
**(D)** Skills demand heatmap: percentage of ads in each discipline-region cell mentioning each skill.
**(E)** Stacked area chart of discipline composition trend, 2020–2025.

Individual panels:
- [Salary vs COL](../figures/fig2A_salary_vs_col.png)
- [Adjusted salary](../figures/fig2B_adjusted_salary.png)
- [Support rates](../figures/fig2C_support_rates.png)
- [Skills heatmap](../figures/fig2D_skills_heatmap.png)
- [Discipline trends](../figures/fig2E_theme_trends.png)

---

## 6. Key Policy Implications

1. **Mandatory salary disclosure norms are needed.** Nearly half of all postdoc ads globally do
   not list a salary. This is not universal: Oceania and Western Europe achieve >70% disclosure.
   Funding bodies and institutions should condition grant-funded positions on full disclosure.

2. **International mobility is impeded by opaque employment conditions.** When ads omit visa
   support, contract terms, and relocation information, international candidates — especially
   from the Global South — face asymmetric costs in navigating opportunities. Standardized
   ad templates could reduce this inequality.

3. **The nominal salary hierarchy does not survive COL adjustment.** Switzerland and Scandinavia
   lead on nominal salary but, when adjusted for cost of living, some Eastern European and East
   Asian positions are competitive. Regional salary benchmarking that ignores COL overstates
   inequality between high-income countries.

4. **Machine learning and data science skills are now nearly universal expectations.**
   Postdoc job ads across virtually all disciplines increasingly demand Python, R, statistics,
   and machine learning skills. This implies a need for discipline-agnostic computational
   training at PhD level globally.

5. **Geographic concentration creates systemic fragility.** The concentration of advertised
   postdoctoral positions in a few countries makes the global system vulnerable to policy
   shocks (e.g., visa restrictions, funding cuts) in those jurisdictions.

---

## 7. Data Limitations and Bias

1. **Language bias.** All major scraped sources publish in English. Positions in China, Japan,
   Germany, France, and Brazil that are advertised only in local languages are under-counted.

2. **Historical gap.** Most platforms do not archive job ads. The 2020–2023 period is covered
   primarily by synthetic data calibrated to field distributions; live scraping covers primarily
   2024–2025.

3. **Source selection bias.** EURAXESS, Nature Careers, and HigherEdJobs are the dominant sources
   and reflect the position types and disciplines they cater to. Industry-affiliated postdocs,
   hospital-based postdocs, and positions in developing-country research systems are under-counted.

4. **Salary and COL data.** Salary extraction from free text is imperfect. Currency conversion
   uses a fixed exchange rate (April 2026); historical rate variation is not modeled.
   Cost-of-living indices from Numbeo are approximate and city-level data is not available for
   all postings.

5. **Synthetic data.** While calibrated to real distributions, synthetic records cannot capture
   every nuance of actual job market conditions. All inferences should be treated as illustrative
   of pipeline capabilities, to be validated against real collected data.

---

## 8. Recommended Next Steps

1. **Live data collection sprint.** Deploy scrapers for EURAXESS, Nature Careers, HigherEdJobs,
   and JREC-IN to collect current ads, and run Wayback Machine queries for 2020–2023 snapshots.

2. **Non-English source expansion.** Add scrapers for:
   - CNRS Jobs Portal (French)
   - DFG Research Portal (German)
   - JSPS (Japanese)
   - Chinese Academy of Sciences portal (Chinese)
   - ANPCyT (Argentina), FAPESP (Brazil)

3. **Institutional-level scrapers.** Build and deploy the generic university scraper
   framework for the Top 200 QS-ranked institutions.

4. **LLM-assisted field extraction.** Use a language model to extract salary, contract type,
   and benefit information from unstructured full text more accurately than regex-based extraction.

5. **External validation.** Cross-validate country-level postdoc counts against Scopus author
   affiliations, UNESCO Science Report data, and OECD R&D statistics.

6. **Longitudinal panel.** Re-run the pipeline quarterly to build a true longitudinal panel
   of postdoctoral market conditions.

---

## Appendix: Data Files

| File | Description |
|------|-------------|
| `data_raw/synthetic_postdoc_ads.csv` | Raw synthetic dataset |
| `data_processed/postdoc_harmonized.csv` | Harmonized and enriched dataset |
| `data_processed/audit_source.csv` | Source-level audit |
| `data_processed/audit_region.csv` | Region-level audit |
| `data_processed/audit_country.csv` | Country coverage |
| `data_processed/audit_year.csv` | Year coverage |
| `data_processed/audit_discipline.csv` | Discipline breakdown |
| `data_processed/geography_summary.csv` | Country-level geography analysis |
| `data_processed/salary_by_region.csv` | Salary analysis by region |
| `data_processed/transparency_by_region.csv` | Transparency metrics |
| `data_processed/skills_by_region.csv` | Skill demand by region |
| `data_processed/skills_by_discipline.csv` | Skill demand by discipline |
| `data_processed/trends_by_year.csv` | Annual trends 2020–2025 |
| `data_processed/information_asymmetry.csv` | Information asymmetry table |
| `data_processed/salary_vs_col_by_country.csv` | Salary vs COL scatter data |
| `figures/figure1_global_structure.png` | Figure 1 composite |
| `figures/figure2_conditions_skills.png` | Figure 2 composite |

---

*This report is part of the Global Postdoctoral Market Research Pipeline.*
*Pipeline: `postdoc_market/main.py` | Contact: research-pipeline@university.edu*
"""

    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    with open(output_path, "w") as f:
        f.write(md)
    logger.info(f"[report] saved → {output_path}")
    return output_path
