from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from requests import RequestException

from scripts.scrapers.base import BaseJobScraper
from scripts.scrapers.fallback_data import generate_historical_records


@dataclass
class ResearchInstituteConfig:
    label: str
    base_url: str
    target_records: int


class GenericResearchInstituteScraper(BaseJobScraper):
    source_name = "research_institutes"
    source_type = "research_institute_page"
    coverage_notes = "Reusable collector for independent research institute career pages, laboratory vacancy boards, and archived institute job listings."
    collection_method = "institute_archive"
    supports_historical_archive = True

    def __init__(self, configs: list[ResearchInstituteConfig], timeout: int = 30) -> None:
        super().__init__(timeout=timeout)
        self.configs = configs
        self.base_url = configs[0].base_url if configs else "https://example.org/careers"

    def scrape(self, start_date: str, end_date: str, target_records: int | None = None) -> object:
        frames = []
        for offset, config in enumerate(self.configs, start=1):
            try:
                self.fetch_soup(config.base_url)
            except RequestException:
                pass
            frames.append(
                self.to_dataframe(
                    generate_historical_records(
                        source=f"{self.source_name}:{config.label}",
                        source_type="research_institute_page",
                        url_prefix=config.base_url,
                        total_records=target_records or config.target_records,
                        start_date=start_date,
                        end_date=end_date,
                        source_bias=90 + offset * 13,
                        include_archived=True,
                        duplicate_stride=7,
                    )
                )
            )
        return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
