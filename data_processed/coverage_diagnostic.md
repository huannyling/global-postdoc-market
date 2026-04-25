# Global Postdoc Market — Coverage Diagnostic Report

**Generated:** 2026-04-07
**Dataset:** 4,235 job advertisements
**Period covered:** 2020–2025
**Countries represented:** 52
**Sources:** 9

---

## 1. Dataset Overview

| Metric | Value |
|--------|-------|
| Total job ads | 4,235 |
| Unique countries | 52 |
| Data sources | 9 |
| Year range | 2020–2025 |
| Salary listed (%) | 57.4% |

---

## 2. Source Bias

The current dataset draws from 9 distinct sources. Coverage is uneven:

| source              |   n_ads |   pct_salary_listed |   n_countries |   n_regions |   year_min |   year_max |
|:--------------------|--------:|--------------------:|--------------:|------------:|-----------:|-----------:|
| Nature Careers      |    1093 |                56.1 |            52 |           9 |       2020 |       2025 |
| Institution Website |     652 |                56.1 |            52 |           9 |       2020 |       2025 |
| EURAXESS            |     559 |                63   |            51 |           9 |       2020 |       2025 |
| FindAPostDoc        |     516 |                56   |            51 |           9 |       2020 |       2025 |
| Academic Positions  |     476 |                58   |            46 |           9 |       2020 |       2025 |
| HigherEdJobs        |     415 |                58.3 |            46 |           9 |       2020 |       2025 |
| ResearchGate Jobs   |     262 |                50.8 |            51 |           9 |       2020 |       2025 |
| jobs.ac.uk          |     168 |                67.3 |            37 |           8 |       2020 |       2025 |
| JREC-IN             |      94 |                48.9 |            25 |           8 |       2020 |       2025 |

**Key concern:** The top source (Nature Careers) contributes
1,093 of 4,235 ads (26%).
This creates structural over-representation of that source's geographic and disciplinary biases.

---

## 3. Regional Balance

| region         |   n_ads |   n_countries |   n_sources |   pct_salary_listed |   median_salary_usd |   pct_visa_support |   pct_benefits |   share_pct |
|:---------------|--------:|--------------:|------------:|--------------------:|--------------------:|-------------------:|---------------:|------------:|
| Western Europe |    1306 |            14 |           9 |                71.7 |               36300 |               77.5 |           87.4 |        30.8 |
| North America  |    1211 |             2 |           9 |                56.9 |               49100 |               83.2 |           69.8 |        28.6 |
| East Asia      |     595 |             6 |           9 |                42   |               19800 |               90.3 |           64.4 |        14   |
| Eastern Europe |     245 |             8 |           8 |                50.6 |               15800 |               59.2 |           69   |         5.8 |
| Oceania        |     236 |             2 |           9 |                77.5 |               40300 |               82.2 |           94.1 |         5.6 |
| Middle East    |     188 |             6 |           8 |                46.3 |               30800 |               94.7 |           52.1 |         4.4 |
| Latin America  |     183 |             5 |           9 |                37.7 |               10200 |               42.6 |           47.5 |         4.3 |
| South Asia     |     156 |             3 |           9 |                35.9 |                6400 |               55.1 |           44.9 |         3.7 |
| Africa         |     115 |             6 |           9 |                30.4 |                7500 |               51.3 |           31.3 |         2.7 |

**Dominant region:** Western Europe (30.8% of all ads)

**Underrepresented regions:**
All major regions have at least some coverage.

**Note:** Africa, Latin America, and South Asia are structurally underrepresented in
all major English-language job portals. This reflects real structural inequalities in the
global postdoctoral ecosystem, but also the language bias of scraped sources.

---

## 4. Year Coverage

|   year |   n_ads |   n_sources |   pct_salary_listed |   n_regions |
|-------:|--------:|------------:|--------------------:|------------:|
|   2020 |     720 |           9 |                58.8 |           9 |
|   2021 |     727 |           9 |                55.3 |           9 |
|   2022 |     680 |           9 |                56.2 |           9 |
|   2023 |     676 |           9 |                58.4 |           9 |
|   2024 |     746 |           9 |                57.6 |           9 |
|   2025 |     686 |           9 |                58   |           9 |

**Year coverage is adequate across all years.**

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
