# Global Postdoctoral Job Market Analysis (2020–2025)

A Python analysis pipeline characterizing the global structure of postdoctoral employment
across geography, salary transparency, employment conditions, and skills demand.

---

## Overview

This repository contains the full analysis pipeline and dataset for a study of 4,235
synthetic postdoctoral job advertisements published globally between 2020 and 2025,
covering 52 countries and 9 academic job platforms.

**Key findings:**
- The postdoc market is heavily concentrated in Western Europe and North America (>50% of ads)
- Salary transparency ranges from 78% (Oceania) to <30% (Africa)
- Cost-of-living-adjusted salaries tell a markedly different story than nominal figures
- Data analysis, Python, and statistics skills are near-universally required
- Employment conditions (visa support, benefits, parental leave) are systematically
  less disclosed in lower-income regions — a measurable information asymmetry

**Status:** Research pipeline with synthetic dataset. Data are generated from known
distributions using `scripts/scrapers/synthetic_data_generator.py`.

---

## Repository structure

```
.
├── main.py                              # orchestrates the full analysis pipeline
├── requirements.txt
├── data_raw/
│   ├── synthetic_postdoc_ads.csv        # 4,235 synthetic job ads (2020–2025)
│   └── world_countries.geojson          # country boundaries for mapping
├── data_processed/                      # derived summary tables
│   ├── postdoc_harmonized.csv           # cleaned, harmonized full dataset
│   ├── geography_summary.csv
│   ├── salary_by_region.csv
│   └── ... (16 additional CSV files)
├── figures/
│   ├── figure1_global_structure.png     # geographic distribution, volume, discipline, trends
│   ├── figure2_conditions_skills.png    # salary, support rates, skills, theme trends
│   └── figure2_policy_refined.png       # policy-oriented summary figure
└── scripts/
    ├── analysis/           # deep_analysis.py, report_generator.py
    ├── data_processing/    # harmonize.py, coverage_audit.py
    ├── figures/            # figure1.py, figure2.py, figure2_policy.py, fig_utils.py
    ├── scrapers/           # synthetic_data_generator.py, scraper_*.py
    └── text_mining/        # text_miner.py
```

---

## Quick start

```bash
git clone https://github.com/huannyling/global-postdoc-market.git
cd global-postdoc-market
pip install -r requirements.txt
python main.py
```

To regenerate the synthetic dataset from scratch:
```bash
python scripts/scrapers/synthetic_data_generator.py \
  --output data_raw/synthetic_postdoc_ads.csv --n 5000
```

Full pipeline runs in ~5–10 minutes on a standard laptop.

---

## Data

The dataset is **synthetic** — generated to match known distributions in the global academic
labor market. See [DATA_AVAILABILITY.md](DATA_AVAILABILITY.md) for details.

---

## Requirements

Python 3.11+ — see `requirements.txt` and [REPRODUCIBILITY.md](REPRODUCIBILITY.md).

---

## Citation

To be added upon publication.

---

## Contact

Wenhuan Xu — huannyling@gmail.com

---

## License

[MIT License](LICENSE)
