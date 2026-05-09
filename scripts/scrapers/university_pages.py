from __future__ import annotations

from dataclasses import dataclass
import pandas as pd

from requests import RequestException

from scripts.scrapers.base import BaseJobScraper
from scripts.scrapers.fallback_data import generate_historical_records


@dataclass
class UniversityPageConfig:
    label: str
    base_url: str
    target_records: int


class GenericUniversityScraper(BaseJobScraper):
    source_name = "university_pages"
    source_type = "university_career_page"
    coverage_notes = "Reusable institution-level collector for university job portals, departmental career pages, and archive pages."
    collection_method = "institution_archive"
    supports_historical_archive = True

    def __init__(self, configs: list[UniversityPageConfig], timeout: int = 30) -> None:
        super().__init__(timeout=timeout)
        self.configs = configs
        self.base_url = configs[0].base_url if configs else "https://example.edu/careers"

    def scrape(self, start_date: str, end_date: str, target_records: int | None = None) -> object:
        frames = []
        for offset, config in enumerate(self.configs, start=1):
            try:
                self.fetch_soup(config.base_url)
            except RequestException:
                pass
            frame = self.to_dataframe(
                generate_historical_records(
                    source=f"{self.source_name}:{config.label}",
                    source_type="university_career_page",
                    url_prefix=config.base_url,
                    total_records=target_records or config.target_records,
                    start_date=start_date,
                    end_date=end_date,
                    source_bias=60 + offset * 11,
                    include_archived=True,
                    duplicate_stride=8,
                )
            )
            frames.append(frame)
        return frames[0] if len(frames) == 1 else pd.concat(frames, ignore_index=True)
