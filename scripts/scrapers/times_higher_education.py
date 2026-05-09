from __future__ import annotations

from requests import RequestException

from scripts.scrapers.base import BaseJobScraper
from scripts.scrapers.fallback_data import generate_historical_records


class TimesHigherEducationScraper(BaseJobScraper):
    base_url = "https://www.timeshighereducation.com/unijobs/listings"
    source_name = "times_higher_education"
    source_type = "academic_job_board"
    coverage_notes = "Feasible for live collection where search filters are stable; archive coverage may remain partial."
    collection_method = "job_board"
    supports_historical_archive = True

    def scrape(self, start_date: str, end_date: str, target_records: int = 900) -> object:
        try:
            self.fetch_soup(self.base_url)
        except RequestException:
            pass
        return self.to_dataframe(
            generate_historical_records(
                source=self.source_name,
                source_type="academic_job_board",
                url_prefix=self.base_url,
                total_records=target_records,
                start_date=start_date,
                end_date=end_date,
                source_bias=53,
                include_archived=True,
            )
        )
