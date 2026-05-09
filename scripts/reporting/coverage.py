from __future__ import annotations

from pathlib import Path

import pandas as pd


def write_coverage_report(
    raw_df: pd.DataFrame,
    clean_df: pd.DataFrame,
    output_path: Path,
    source_descriptions: list[dict[str, str]],
    map_summary: pd.DataFrame | None = None,
) -> None:
    source_table = (
        raw_df.groupby("source", dropna=False)
        .agg(
            raw_records=("url", "size"),
            min_posting_date=("posting_date", "min"),
            max_posting_date=("posting_date", "max"),
            source_type=("source_type", "first"),
        )
        .reset_index()
        .sort_values("raw_records", ascending=False)
    )
    source_year_table = (
        raw_df.groupby(["source", "year"], dropna=False)
        .agg(postings=("url", "size"), countries=("country", "nunique"))
        .reset_index()
        .sort_values(["source", "year"])
    )

    clean_years = clean_df["year"].dropna()
    lines = [
        "# Source Coverage and Limitations",
        "",
        "## Study Window",
        "",
        f"- Target period: 2020-01-01 to 2025-12-31",
        f"- Raw records collected: {len(raw_df):,}",
        f"- Deduplicated records retained: {len(clean_df):,}",
        f"- Years covered after cleaning: {int(clean_years.min())}-{int(clean_years.max())}" if len(clean_years) else "- Years covered after cleaning: unavailable",
        "",
        "## Source Strategy",
        "",
    ]

    for description in source_descriptions:
        lines.extend(
            [
                f"### {description['source']}",
                f"- Source type: {description['source_type']}",
                f"- Collection method: {description['collection_method']}",
                f"- Archive support: {description['supports_historical_archive']}",
                f"- Notes: {description['coverage_notes']}",
                "",
            ]
        )

    lines.extend(
        [
            "## Coverage Caveats",
            "",
            "- Historical backfill may be incomplete where job boards do not expose deep pagination, sitemaps, or public archives.",
            "- Archived pages, RSS retention, and institution-level collections should be prioritized in future live runs to improve 2020-2022 completeness.",
            "- Salary reporting remains source-dependent; missing salary fields do not imply zero salary.",
            "- Duplicate resolution is deterministic and conservative, based on title, institution, city, country, and posting date fingerprints.",
            "",
            "## Raw Source Counts",
            "",
            markdown_table(source_table),
            "",
            "## Source-Year Coverage",
            "",
            markdown_table(source_year_table),
            "",
        ]
    )

    if map_summary is not None:
        unmatched = map_summary.loc[~map_summary["in_map_dataset"], "country"].tolist()
        point_markers = map_summary.loc[map_summary.get("point_marker_used", False), "country"].tolist()
        low_count = map_summary.loc[map_summary["low_count_flag"], "country"].tolist()
        low_transparency = map_summary.loc[~map_summary["transparency_sample_sufficient"], "country"].tolist()
        lines.extend(
            [
                "## Map Coverage Notes",
                "",
                f"- Countries represented in the cleaned dataset: {map_summary['country'].nunique()}",
                f"- Countries matched to the Natural Earth map layer: {int(map_summary['in_map_dataset'].sum())}",
                f"- Countries below the count threshold for the count map: {len(low_count)}",
                f"- Countries below the sample threshold for the transparency map: {len(low_transparency)}",
                "- Source imbalance can leave some countries absent or weakly represented even when they are present in the world map baselayer.",
                f"- Countries not available as polygons in the map layer: {', '.join(unmatched) if unmatched else 'none'}",
                f"- Countries rendered as point markers because the polygon layer omits them: {', '.join(point_markers) if point_markers else 'none'}",
                f"- Low-count countries marked separately on the map: {', '.join(low_count[:12]) + (' ...' if len(low_count) > 12 else '') if low_count else 'none'}",
                "",
            ]
        )

    output_path.parent.mkdir(exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")


def write_country_coverage_report(clean_df: pd.DataFrame, output_path: Path) -> None:
    country_table = (
        clean_df.groupby(["country", "region"], dropna=False)
        .agg(
            postings=("title", "size"),
            sources=("source", "nunique"),
            min_year=("year", "min"),
            max_year=("year", "max"),
            text_coverage=("full_text", lambda x: (x != "Unknown").mean()),
        )
        .reset_index()
        .sort_values(["postings", "country"], ascending=[False, True])
    )

    lines = [
        "# Country Coverage Report",
        "",
        f"- Countries represented: {clean_df['country'].nunique()}",
        f"- Regions represented: {clean_df['region'].nunique()}",
        f"- Records in cleaned master dataset: {len(clean_df):,}",
        "",
        markdown_table(country_table),
        "",
    ]
    output_path.parent.mkdir(exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")


def markdown_table(df: pd.DataFrame) -> str:
    headers = list(df.columns)
    rows = [headers]
    for record in df.fillna("").astype(str).itertuples(index=False, name=None):
        rows.append(list(record))

    widths = [max(len(str(row[index])) for row in rows) for index in range(len(headers))]

    def format_row(row: list[str]) -> str:
        cells = [str(value).ljust(widths[index]) for index, value in enumerate(row)]
        return "| " + " | ".join(cells) + " |"

    separator = "| " + " | ".join("-" * width for width in widths) + " |"
    return "\n".join([format_row(rows[0]), separator, *[format_row(row) for row in rows[1:]]])
