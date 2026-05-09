# Global Postdoc Market

Research code and selected public data for a global postdoctoral job-market mapping project. This repository packages the current `v2` collection and analysis workflow, with a focus on reproducible scraping, dataset harmonization, summary tables, and publication-style figures.

## Current Public Release

- Core release file: `data_processed/postdoc_jobs_master_real_v2_final.csv`
- Postdoc-equivalent records: 2,896
- Position mix: 2,303 `postdoc` and 593 `research_fellow`
- Observed posting years in the current public file: 2024-2026
- Sources currently represented: `euraxess`, `euro_science_jobs`, `jobs_ac_uk`, `linkedin_jobs`, `nature_careers_playwright`, `science_careers`, `the_unijobs`
- Largest observed country counts in the current file include the United States (722), United Kingdom (439), Germany (167), Singapore (159), and China (144)

This GitHub upload is intentionally selective. It keeps the reusable codebase, core processed data, coverage notes, and representative figures, while leaving out manuscript drafts, reference libraries, caches, and timestamped snapshots.

## Repository Layout

- `scripts/`: collection, cleaning, enrichment, analysis, and reporting scripts
- `data_raw/`: latest combined raw exports used by the pipeline
- `data_processed/`: cleaned master tables, analysis-ready subsets, summary tables, and plot tables
- `docs/`: source coverage and country coverage notes
- `figures/`: representative rendered figures for the current release
- `main.py`: end-to-end pipeline for the baseline collection workflow

## Key Files Included

- `data_processed/postdoc_jobs_master_real_v2_final.csv`: current public analysis table
- `data_processed/summary_*.csv`: summary tables by source, country, region, discipline, and time
- `data_processed/plot_tables/`: figure-ready panel tables
- `docs/source_coverage_and_limitations.md`: source-level methods and limitations
- `docs/country_coverage_report.md`: country-level coverage notes
- `figures/figure1_v2.png` and `figures/figure2_v2.png`: representative figure outputs

## Environment

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python -m playwright install chromium
```

## Main Workflows

Rebuild the baseline pipeline:

```bash
python main.py
```

Collect updates from the revised source collectors:

```bash
python -m scripts.collect_new_sources --sources euraxess,the_unijobs
```

Rebuild analysis subsets after the `v2` update:

```bash
python -m scripts.build_analysis_datasets
```

Refresh summary report and representative figures:

```bash
python -m scripts.generate_v2_report
python scripts/make_v2_figures.py
```

## Notes on Interpretation

- The repository reflects platform-visible postings, not the full underlying postdoc market.
- Coverage is shaped by platform accessibility, language, and anti-bot constraints.
- Different outputs in `data_processed/` reflect different pipeline stages; for public use, start from `postdoc_jobs_master_real_v2_final.csv` and the `summary_*.csv` tables.
- Raw and processed timestamp snapshots are excluded from version control to keep the repository lightweight.
