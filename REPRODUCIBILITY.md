# REPRODUCIBILITY.md

## Environment

| Item | Value |
|------|-------|
| Language | Python 3.11+ |
| OS tested | macOS 14 (Sonoma) |
| Estimated runtime | ~5–10 minutes (full pipeline) |

## Install dependencies

```bash
pip install -r requirements.txt
```

Key packages: pandas, numpy, matplotlib, seaborn, geopandas, scipy, scikit-learn,
nltk, rapidfuzz, requests, beautifulsoup4.

## Step-by-step reproduction

### Step 1 — Run the full pipeline

```bash
python main.py
```

This executes all steps in order: data harmonization → analysis → figure generation → report.
Output goes to `data_processed/`, `figures/`.

### Step 2 — Run individual modules

```bash
# Data harmonization only
python -c "from scripts.data_processing.harmonize import harmonize; harmonize()"

# Deep analysis only
python -c "from scripts.analysis.deep_analysis import run_all; run_all()"

# Regenerate Figure 1
python scripts/figures/figure1.py

# Regenerate Figure 2
python scripts/figures/figure2_policy.py
```

### Step 3 — Regenerate the synthetic dataset (optional)

```bash
python scripts/scrapers/synthetic_data_generator.py \
  --output data_raw/synthetic_postdoc_ads.csv --n 5000
```

Then re-run `main.py` to propagate through the pipeline.

## Random seeds

The synthetic data generator uses a fixed random seed (see `synthetic_data_generator.py`).
Results are fully deterministic given the same seed and N.

## Known issues

- `geopandas` may require additional system libraries on Linux (`libgdal`, `libproj`).
  On macOS: `brew install gdal`.
- Some NLTK corpora are downloaded automatically on first run; an internet connection
  is required for the first execution.
