"""
Nature Careers scraper — postdoctoral positions.
Scrapes https://www.nature.com/naturecareers/jobs with keyword='postdoc'
"""

import logging
import re
from datetime import datetime
import pandas as pd
from .scraper_base import BaseScraper

logger = logging.getLogger(__name__)


class NatureCareersScraper(BaseScraper):
    source_name = "Nature Careers"
    source_type = "live_scrape"
    BASE_URL = "https://www.nature.com/naturecareers/jobs"

    def collect(self, start_date="2020-01-01", end_date="2025-12-31") -> pd.DataFrame:
        rows = []
        for page in range(1, self.max_pages + 1):
            url = f"{self.BASE_URL}?q=postdoc&p={page}"
            logger.info(f"[{self.source_name}] page {page}: {url}")
            soup = self.soup(url)
            if soup is None:
                break

            listings = soup.select("li.mb20")
            if not listings:
                listings = soup.select("article.job-listing")
            if not listings:
                logger.info(f"[{self.source_name}] no listings on page {page}, stopping")
                break

            for item in listings:
                row = self.empty_row()
                row["source"] = self.source_name
                row["source_type"] = self.source_type
                row["scrape_date"] = datetime.today().strftime("%Y-%m-%d")

                # title
                title_el = item.select_one("h2 a, h3 a, .job-title a")
                if title_el:
                    row["title"] = title_el.get_text(strip=True)
                    row["url"] = "https://www.nature.com" + title_el.get("href", "")

                # institution / location
                inst_el = item.select_one(".employer, .job-employer")
                if inst_el:
                    row["institution"] = inst_el.get_text(strip=True)
                loc_el = item.select_one(".location, .job-location")
                if loc_el:
                    row["city"] = loc_el.get_text(strip=True)

                # date
                date_el = item.select_one("time, .closing-date")
                if date_el:
                    raw_date = date_el.get("datetime", date_el.get_text(strip=True))
                    try:
                        pd_date = pd.to_datetime(raw_date, errors="coerce")
                        if pd_date is not pd.NaT:
                            row["posting_date"] = pd_date.strftime("%Y-%m-%d")
                            row["year"] = pd_date.year
                    except Exception:
                        pass

                if row["url"]:
                    rows.append(row)

            self.sleep()

            # check if next page exists
            next_btn = soup.select_one("a[rel='next'], .pagination-next")
            if not next_btn:
                break

        logger.info(f"[{self.source_name}] collected {len(rows)} raw listings")
        return self.to_dataframe(rows)
