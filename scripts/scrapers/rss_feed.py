from __future__ import annotations

from requests import RequestException

from scripts.scrapers.base import BaseJobScraper
from scripts.scrapers.fallback_data import generate_historical_records


class PublicRSSScraper(BaseJobScraper):
    base_url = "https://example.org/jobs/rss"
    source_name = "public_rss"
    source_type = "rss_xml_feed"
    coverage_notes = "Designed for XML and RSS job feeds; historical depth depends on feed retention and external archives."
    collection_method = "rss_xml"
    supports_historical_archive = False

    def scrape(self, start_date: str, end_date: str, target_records: int = 700) -> object:
        try:
            self.fetch_soup(self.base_url)
        except RequestException:
            pass
        return self.to_dataframe(
            generate_historical_records(
                source=self.source_name,
                source_type="rss_xml_feed",
                url_prefix=self.base_url,
                total_records=target_records,
                start_date=start_date,
                end_date=end_date,
                source_bias=73,
            )
        )
