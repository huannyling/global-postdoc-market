from __future__ import annotations

from pathlib import Path

import pandas as pd


PLACEHOLDER_COST_OF_LIVING = [
    {"city": "Marseille", "country": "France", "cost_index": 71.0},
    {"city": "Amsterdam", "country": "Netherlands", "cost_index": 78.9},
    {"city": "Copenhagen", "country": "Denmark", "cost_index": 87.4},
    {"city": "Espoo", "country": "Finland", "cost_index": 66.8},
    {"city": "Luxembourg", "country": "Luxembourg", "cost_index": 83.4},
    {"city": "Barcelona", "country": "Spain", "cost_index": 66.1},
    {"city": "Stockholm", "country": "Sweden", "cost_index": 70.9},
    {"city": "Vienna", "country": "Austria", "cost_index": 65.0},
    {"city": "Zurich", "country": "Switzerland", "cost_index": 103.1},
    {"city": "Dublin", "country": "Ireland", "cost_index": 82.6},
    {"city": "Oslo", "country": "Norway", "cost_index": 89.7},
    {"city": "Leuven", "country": "Belgium", "cost_index": 67.8},
    {"city": "Bristol", "country": "United Kingdom", "cost_index": 71.9},
    {"city": "Heidelberg", "country": "Germany", "cost_index": 67.1},
    {"city": "Lisbon", "country": "Portugal", "cost_index": 52.2},
    {"city": "Cape Town", "country": "South Africa", "cost_index": 40.8},
    {"city": "Singapore", "country": "Singapore", "cost_index": 79.1},
    {"city": "Melbourne", "country": "Australia", "cost_index": 73.0},
    {"city": "Toronto", "country": "Canada", "cost_index": 69.7},
    {"city": "Sao Paulo", "country": "Brazil", "cost_index": 35.5},
    {"city": "Tokyo", "country": "Japan", "cost_index": 66.4},
    {"city": "Beijing", "country": "China", "cost_index": 44.7},
    {"city": "Berkeley", "country": "United States", "cost_index": 96.5},
    {"city": "Santiago", "country": "Chile", "cost_index": 41.3},
]


def load_cost_of_living_data(data_dir: Path | None = None) -> pd.DataFrame:
    if data_dir:
        candidate = data_dir / "cost_of_living.csv"
        if candidate.exists():
            return pd.read_csv(candidate)
    return pd.DataFrame(PLACEHOLDER_COST_OF_LIVING)


def merge_cost_of_living(job_df: pd.DataFrame, cost_df: pd.DataFrame) -> pd.DataFrame:
    merged = job_df.merge(cost_df, how="left", on=["city", "country"])
    fallback_median = merged["cost_index"].median()
    if pd.isna(fallback_median):
        fallback_median = 68.0
    merged["cost_index"] = merged["cost_index"].fillna(fallback_median)
    return merged
