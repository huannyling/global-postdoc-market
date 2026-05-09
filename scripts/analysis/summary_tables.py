from __future__ import annotations

from pathlib import Path

import pandas as pd


def save_summary_tables(df: pd.DataFrame, output_dir: Path) -> dict[str, pd.DataFrame]:
    output_dir.mkdir(exist_ok=True)

    tables = {
        "summary_country.csv": (
            df.groupby("country", dropna=False)
            .agg(
                postings=("title", "size"),
                salary_transparency_rate=("salary_listed", lambda x: (x == "yes").mean()),
                median_salary_annual_usd=("salary_annual_usd", "median"),
                full_text_coverage=("full_text", lambda x: (x != "Unknown").mean()),
            )
            .sort_values("postings", ascending=False)
            .reset_index()
        ),
        "summary_region.csv": (
            df.groupby("region", dropna=False)
            .agg(
                postings=("title", "size"),
                median_salary_annual_usd=("salary_annual_usd", "median"),
                median_salary_real_usd=("salary_real_usd", "median"),
            )
            .sort_values("postings", ascending=False)
            .reset_index()
        ),
        "summary_discipline.csv": (
            df.groupby("discipline", dropna=False)
            .agg(
                postings=("title", "size"),
                salary_transparency_rate=("salary_listed", lambda x: (x == "yes").mean()),
                benefits_rate=("benefits_mentioned", lambda x: (x == "yes").mean()),
            )
            .sort_values("postings", ascending=False)
            .reset_index()
        ),
        "summary_salary_transparency.csv": (
            df.groupby(["year", "source"], dropna=False)
            .agg(
                postings=("title", "size"),
                salary_transparency_rate=("salary_listed", lambda x: (x == "yes").mean()),
            )
            .reset_index()
            .sort_values(["year", "source"])
        ),
        "summary_time_trends.csv": (
            df.groupby("year", dropna=False)
            .agg(
                postings=("title", "size"),
                countries=("country", "nunique"),
                disciplines=("discipline", "nunique"),
                median_salary_annual_usd=("salary_annual_usd", "median"),
            )
            .reset_index()
            .sort_values("year")
        ),
        "summary_sources.csv": (
            df.groupby("source", dropna=False)
            .agg(
                postings=("title", "size"),
                source_type=("source_type", "first"),
                years_covered=("year", lambda x: f"{int(x.dropna().min())}-{int(x.dropna().max())}" if x.dropna().any() else "live-only"),
                countries=("country", "nunique"),
            )
            .reset_index()
            .sort_values("postings", ascending=False)
        ),
        "summary_source_year_coverage.csv": (
            df.groupby(["source", "year"], dropna=False)
            .agg(
                postings=("title", "size"),
                countries=("country", "nunique"),
                text_coverage=("full_text", lambda x: (x != "Unknown").mean()),
            )
            .reset_index()
            .sort_values(["source", "year"])
        ),
        "summary_country_coverage.csv": (
            df.groupby(["country", "year"], dropna=False)
            .agg(
                postings=("title", "size"),
                sources=("source", "nunique"),
                text_coverage=("full_text", lambda x: (x != "Unknown").mean()),
            )
            .reset_index()
            .sort_values(["country", "year"])
        ),
    }

    for filename, table in tables.items():
        table.to_csv(output_dir / filename, index=False)

    return tables
