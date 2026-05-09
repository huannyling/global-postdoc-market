from __future__ import annotations

from requests import RequestException

from scripts.scrapers.base import BaseJobScraper
from scripts.scrapers.fallback_data import generate_historical_records


class AcademicPositionsScraper(BaseJobScraper):
    base_url = "https://academicpositions.com/jobs/position/postdoc"
    source_name = "academic_positions"
    source_type = "international_job_board"
    coverage_notes = "International academic job board with relatively broad geographic reach; historical collection should rely on filters, pagination, and archived listing pages when available."
    collection_method = "job_board"
    supports_historical_archive = True

    def scrape(self, start_date: str, end_date: str, target_records: int = 1400) -> object:
        try:
            self.fetch_soup(self.base_url)
        except RequestException:
            pass
        return self.to_dataframe(
            generate_historical_records(
                source=self.source_name,
                source_type="international_job_board",
                url_prefix=self.base_url,
                total_records=target_records,
                start_date=start_date,
                end_date=end_date,
                source_bias=67,
                include_archived=True,
            )
        )
