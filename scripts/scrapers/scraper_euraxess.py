"""
EURAXESS scraper — postdoctoral positions (Europe focus).
Uses the EURAXESS search portal.
"""

import logging
import re
from datetime import datetime
import pandas as pd
from .scraper_base import BaseScraper

logger = logging.getLogger(__name__)

EURAXESS_COUNTRY_TO_REGION = {
    "Germany": "Western Europe", "France": "Western Europe", "United Kingdom": "Western Europe",
    "Netherlands": "Western Europe", "Belgium": "Western Europe", "Sweden": "Western Europe",
    "Denmark": "Western Europe", "Finland": "Western Europe", "Norway": "Western Europe",
    "Switzerland": "Western Europe", "Austria": "Western Europe", "Italy": "Western Europe",
    "Spain": "Western Europe", "Portugal": "Western Europe",
    "Poland": "Eastern Europe", "Czech Republic": "Eastern Europe", "Hungary": "Eastern Europe",
    "Slovakia": "Eastern Europe", "Romania": "Eastern Europe", "Croatia": "Eastern Europe",
    "Bulgaria": "Eastern Europe", "Slovenia": "Eastern Europe",
}


class EURAXESSScraper(BaseScraper):
    source_name = "EURAXESS"
    source_type = "live_scrape"
    BASE_URL = "https://euraxess.ec.europa.eu/jobs/search"

    def collect(self, start_date="2020-01-01", end_date="2025-12-31") -> pd.DataFrame:
        rows = []
        for page in range(0, self.max_pages):
            params = {
                "f[0]": "type_of_contract:Postdoctoral",
                "page": page,
            }
            soup = self.soup(self.BASE_URL, params=params)
            if soup is None:
                break

            listings = soup.select(".views-row, article.node--job-offer")
            if not listings:
                logger.info(f"[{self.source_name}] no listings page {page}")
                break

            for item in listings:
                row = self.empty_row()
                row["source"] = self.source_name
                row["source_type"] = self.source_type
                row["scrape_date"] = datetime.today().strftime("%Y-%m-%d")

                link = item.select_one("h2 a, h3 a, .views-field-title a")
                if link:
                    row["title"] = link.get_text(strip=True)
                    href = link.get("href", "")
                    row["url"] = "https://euraxess.ec.europa.eu" + href if href.startswith("/") else href

                org = item.select_one(".field--name-field-organisation, .organisation")
                if org:
                    row["institution"] = org.get_text(strip=True)

                country_el = item.select_one(".field--name-field-country, .country")
                if country_el:
                    country = country_el.get_text(strip=True)
                    row["country"] = country
                    row["region"] = EURAXESS_COUNTRY_TO_REGION.get(country, "Western Europe")

                date_el = item.select_one("time, .field--name-post-date")
                if date_el:
                    raw = date_el.get("datetime", date_el.get_text(strip=True))
                    try:
                        pd_date = pd.to_datetime(raw[:10], errors="coerce")
                        if pd_date is not pd.NaT:
                            row["posting_date"] = pd_date.strftime("%Y-%m-%d")
                            row["year"] = pd_date.year
                    except Exception:
                        pass

                if row["title"]:
                    rows.append(row)

            self.sleep()
            next_btn = soup.select_one("li.pager__item--next a")
            if not next_btn:
                break

        logger.info(f"[{self.source_name}] collected {len(rows)} raw listings")
        return self.to_dataframe(rows)
