import os
from datetime import datetime, timezone

from scripts.config import DATA_PROCESSED_DIR, DATA_RAW_DIR, DOCS_DIR, END_DATE, FIGURES_DIR, PROJECT_ROOT, START_DATE

os.environ.setdefault("MPLCONFIGDIR", str(PROJECT_ROOT / ".mplconfig"))

import pandas as pd

from scripts.analysis.plot_figures import generate_all_figures
from scripts.analysis.summary_tables import save_summary_tables
from scripts.analysis.world_maps import generate_world_maps
from scripts.data_processing.clean_jobs import clean_job_dataset
from scripts.reporting.coverage import write_country_coverage_report, write_coverage_report
from scripts.scrapers.registry import build_scrapers
from scripts.text_mining.extract_job_features import extract_job_features
from scripts.text_mining.topic_keyword_analysis import run_topic_keyword_analysis


def main() -> None:
    DATA_RAW_DIR.mkdir(exist_ok=True)
    DATA_PROCESSED_DIR.mkdir(exist_ok=True)
    FIGURES_DIR.mkdir(exist_ok=True)
    DOCS_DIR.mkdir(exist_ok=True)

    run_timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    raw_snapshot_dir = DATA_RAW_DIR / "snapshots" / run_timestamp
    processed_snapshot_dir = DATA_PROCESSED_DIR / "snapshots" / run_timestamp
    plot_tables_dir = DATA_PROCESSED_DIR / "plot_tables"
    plot_tables_snapshot_dir = processed_snapshot_dir / "plot_tables"
    raw_snapshot_dir.mkdir(parents=True, exist_ok=True)
    processed_snapshot_dir.mkdir(parents=True, exist_ok=True)
    plot_tables_dir.mkdir(parents=True, exist_ok=True)
    plot_tables_snapshot_dir.mkdir(parents=True, exist_ok=True)

    scrapers = build_scrapers()
    raw_frames: list[pd.DataFrame] = []
    source_descriptions: list[dict[str, str]] = []

    for scraper in scrapers:
        frame = scraper.scrape(start_date=START_DATE, end_date=END_DATE)
        source_slug = scraper.source_name.replace(":", "_")
        frame.to_csv(raw_snapshot_dir / f"{source_slug}_jobs_raw.csv", index=False)
        frame.to_json(raw_snapshot_dir / f"{source_slug}_jobs_raw.json", orient="records", indent=2)
        raw_frames.append(frame)
        source_descriptions.append(
            {
                "source": scraper.source_name,
                "source_type": getattr(scraper, "source_type", "mixed"),
                "collection_method": scraper.collection_method,
                "supports_historical_archive": "yes" if scraper.supports_historical_archive else "no",
                "coverage_notes": scraper.coverage_notes,
            }
        )

    raw_df = pd.concat(raw_frames, ignore_index=True)
    raw_df.to_csv(DATA_RAW_DIR / "postdoc_jobs_raw_latest.csv", index=False)
    raw_df.to_json(DATA_RAW_DIR / "postdoc_jobs_raw_latest.json", orient="records", indent=2)
    raw_df.to_csv(raw_snapshot_dir / "postdoc_jobs_raw_combined.csv", index=False)
    raw_df.to_json(raw_snapshot_dir / "postdoc_jobs_raw_combined.json", orient="records", indent=2)

    clean_df = clean_job_dataset(raw_df, project_root=PROJECT_ROOT)
    clean_df = extract_job_features(clean_df)
    clean_df.to_csv(DATA_PROCESSED_DIR / "postdoc_jobs_master_clean.csv", index=False)
    clean_df.to_json(DATA_PROCESSED_DIR / "postdoc_jobs_master_clean.json", orient="records", indent=2)
    clean_df.to_csv(processed_snapshot_dir / "postdoc_jobs_master_clean.csv", index=False)
    clean_df.to_json(processed_snapshot_dir / "postdoc_jobs_master_clean.json", orient="records", indent=2)

    topic_dir = DATA_PROCESSED_DIR / "topic_mining"
    topic_snapshot_dir = processed_snapshot_dir / "topic_mining"
    topic_figures_dir = FIGURES_DIR / "topic_mining"
    topic_figures_snapshot_dir = FIGURES_DIR / "snapshots" / run_timestamp / "topic_mining"
    run_topic_keyword_analysis(clean_df, topic_dir, topic_figures_dir)
    run_topic_keyword_analysis(clean_df, topic_snapshot_dir, topic_figures_snapshot_dir)

    summary_tables = save_summary_tables(clean_df, DATA_PROCESSED_DIR)
    save_summary_tables(clean_df, processed_snapshot_dir)
    generate_all_figures(clean_df, FIGURES_DIR, tables_dir=plot_tables_dir)
    generate_all_figures(clean_df, FIGURES_DIR / "snapshots" / run_timestamp, tables_dir=plot_tables_snapshot_dir)
    map_summary = generate_world_maps(clean_df, FIGURES_DIR, DATA_PROCESSED_DIR / "country_summary_for_maps.csv")
    generate_world_maps(clean_df, FIGURES_DIR / "snapshots" / run_timestamp, processed_snapshot_dir / "country_summary_for_maps.csv")

    coverage_path = DOCS_DIR / "source_coverage_and_limitations.md"
    country_coverage_path = DOCS_DIR / "country_coverage_report.md"
    write_coverage_report(raw_df, clean_df, coverage_path, source_descriptions, map_summary=map_summary)
    write_country_coverage_report(clean_df, country_coverage_path)

    print(f"Run timestamp: {run_timestamp}")
    print(f"Raw records: {len(raw_df):,}")
    print(f"Deduplicated clean records: {len(clean_df):,}")
    print(f"Years covered: {int(clean_df['year'].min())}-{int(clean_df['year'].max())}")
    print(summary_tables["summary_sources.csv"].to_string(index=False))


if __name__ == "__main__":
    main()
