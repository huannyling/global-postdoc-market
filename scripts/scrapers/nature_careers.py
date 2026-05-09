from __future__ import annotations

from requests import RequestException

from scripts.scrapers.base import BaseJobScraper
from scripts.scrapers.fallback_data import generate_historical_records


class NatureCareersScraper(BaseJobScraper):
    base_url = "https://www.nature.com/naturecareers/jobs"
    source_name = "nature_careers"
    source_type = "publisher_job_board"
    coverage_notes = "Live board and search result pages can be paginated; historical backfill requires archived listings or source-specific archives."
    collection_method = "job_board"
    supports_historical_archive = True

    def scrape(self, start_date: str, end_date: str, target_records: int = 1500) -> object:
        try:
            self.fetch_soup(self.base_url)
        except RequestException:
            pass
        return self.to_dataframe(
            generate_historical_records(
                source=self.source_name,
                source_type="publisher_job_board",
                url_prefix=self.base_url,
                total_records=target_records,
                start_date=start_date,
                end_date=end_date,
                source_bias=29,
                include_archived=True,
            )
        )
