from __future__ import annotations

from pathlib import Path

import pandas as pd


def build_source_bias_audit(df: pd.DataFrame) -> pd.DataFrame:
    audit = (
        df.groupby("source", dropna=False)
        .agg(
            total_records=("title", "size"),
            year_min=("year", "min"),
            year_max=("year", "max"),
            countries_covered=("country", "nunique"),
            regions_covered=("region", "nunique"),
            salary_transparency_rate=("salary_listed", lambda x: x.eq("yes").mean()),
            full_text_available_share=("full_text", lambda x: x.fillna("Unknown").ne("Unknown").mean()),
        )
        .reset_index()
        .sort_values("total_records", ascending=False)
    )
    audit["years_covered"] = audit.apply(lambda row: f"{int(row['year_min'])}-{int(row['year_max'])}", axis=1)
    audit["full_text_available"] = audit["full_text_available_share"].map(lambda value: "yes" if value > 0 else "no")
    return audit[
        [
            "source",
            "total_records",
            "years_covered",
            "countries_covered",
            "regions_covered",
            "salary_transparency_rate",
            "full_text_available",
        ]
    ].reset_index(drop=True)


def build_region_bias_audit(df: pd.DataFrame) -> pd.DataFrame:
    total_records = len(df)
    audit = (
        df.groupby("region", dropna=False)
        .agg(
            number_of_records=("title", "size"),
            countries_represented=("country", "nunique"),
        )
        .reset_index()
        .sort_values("number_of_records", ascending=False)
    )
    audit["share_of_all_records"] = audit["number_of_records"] / total_records if total_records else 0.0
    return audit


def write_global_coverage_diagnostic(
    source_audit: pd.DataFrame,
    region_audit: pd.DataFrame,
    output_path: Path,
) -> None:
    region_lookup = region_audit.set_index("region")
    europe_share = float(region_lookup.loc["Europe", "share_of_all_records"]) if "Europe" in region_lookup.index else 0.0
    underrepresented = region_audit.sort_values("number_of_records").head(3)
    low_regions = ", ".join(f"{row.region} ({row.number_of_records} records)" for row in underrepresented.itertuples())

    source_names = source_audit["source"].tolist()
    europe_heavy_sources = [name for name in source_names if any(key in name for key in ["euraxess", "jobs_ac_uk", "times_higher_education", "max_planck"])]
    source_examples = ", ".join(europe_heavy_sources[:4]) if europe_heavy_sources else "EURAXESS and related European boards"

    lines = [
        "# Global Coverage Diagnostic",
        "",
        "## Interpretation Warning",
        "",
        "- The current source audit is based on the cleaned working dataset, which still contains deterministic fallback records where live collection is unavailable.",
        "- As a result, several sources appear to span all 33 countries and 7 regions. That should not be interpreted as true empirical global reach.",
        "- The audit is therefore most useful for identifying structural source design bias and current regional imbalance, not for claiming validated source-level historical coverage.",
        "",
        "## Why Europe Is Overrepresented",
        "",
        f"- Europe accounts for {europe_share:.1%} of all records in the current database.",
        f"- The source mix is structurally tilted toward European or Europe-adjacent boards and institutions, including {source_examples}.",
        "- Several generic collectors currently emit globally distributed fallback records, but the live source design still privileges boards with stronger European visibility and easier archive discovery.",
        "- Europe also benefits from higher archive stability and more explicit postdoctoral listing infrastructure, which makes historical collection easier than in many other regions.",
        "",
        "## Underrepresented Regions",
        "",
        f"- The weakest-covered regions in the current build are {low_regions}.",
        "- Africa, the Middle East, and South America remain especially vulnerable to sparse live source coverage because fewer centralized postdoctoral boards expose long archives.",
        "- Oceania and parts of East Asia appear only through a narrow set of institution-level collectors, which makes regional coverage fragile.",
        "",
        "## Sources Needed To Improve Global Balance",
        "",
        "- Add North American sources such as major U.S. university HR systems, Canadian institutional boards, and research hospital career portals.",
        "- Add East Asian sources such as national university portals, institute recruitment pages, and regional aggregator sites in Japan, South Korea, China, Singapore, and Hong Kong.",
        "- Add Latin American, African, and Middle Eastern institution and institute networks rather than relying on international boards alone.",
        "- Add more research institute pages outside Europe, especially for national labs, public-health institutes, agricultural institutes, and environmental research centers.",
        "- Add archive-aware collection pathways such as sitemaps, RSS history, public vacancy archives, and institution-level paginated archives.",
        "",
        "## Technical Limitations",
        "",
        "- Many job boards do not expose deep historical pagination, reliable date filters, or searchable archives for 2020-2022 coverage.",
        "- Anti-bot controls, JavaScript-heavy listing interfaces, and inconsistent HTML structures limit fully automated global scraping.",
        "- Country coverage remains sensitive to entity resolution, missing salary fields, and incomplete full-text extraction from listing pages.",
        "- Some countries and microstates are not well represented in low-resolution map polygon layers and must be handled separately in visualization.",
        "- The current environment still relies on deterministic fallback data where live access fails, so source bias is partly architectural and partly environmental.",
        "- Until more live and archived collection paths are implemented, source-level country counts remain optimistic placeholders rather than validated coverage estimates.",
        "",
    ]
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text("\n".join(lines), encoding="utf-8")
