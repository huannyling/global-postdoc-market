"""
HigherEdJobs scraper — postdoctoral positions (North America focus).
"""

import logging
import re
from datetime import datetime
import pandas as pd
from .scraper_base import BaseScraper

logger = logging.getLogger(__name__)


class HigherEdJobsScraper(BaseScraper):
    source_name = "HigherEdJobs"
    source_type = "live_scrape"
    BASE_URL = "https://www.higheredjobs.com/faculty/search.cfm"
    PARAMS = {
        "JobCat": "71",      # postdoc category
        "Region": "0",
        "SubRegion": "0",
        "keyword": "postdoctoral",
    }

    def collect(self, start_date="2020-01-01", end_date="2025-12-31") -> pd.DataFrame:
        rows = []
        for page in range(1, self.max_pages + 1):
            params = {**self.PARAMS, "PageNo": page}
            soup = self.soup(self.BASE_URL, params=params)
            if soup is None:
                break

            listings = soup.select("article.job-record, div.job-listing")
            if not listings:
                listings = soup.select("tr.recordRow")
            if not listings:
                logger.info(f"[{self.source_name}] no listings page {page}")
                break

            for item in listings:
                row = self.empty_row()
                row["source"] = self.source_name
                row["source_type"] = self.source_type
                row["scrape_date"] = datetime.today().strftime("%Y-%m-%d")

                link = item.select_one("a.jobTitle, h2 a, td a")
                if link:
                    row["title"] = link.get_text(strip=True)
                    href = link.get("href", "")
                    row["url"] = "https://www.higheredjobs.com" + href if href.startswith("/") else href

                inst = item.select_one(".institution, .employer, td.institution")
                if inst:
                    row["institution"] = inst.get_text(strip=True)

                loc = item.select_one(".location, td.location")
                if loc:
                    text = loc.get_text(strip=True)
                    parts = [p.strip() for p in text.split(",")]
                    if parts:
                        row["city"] = parts[0]
                        if len(parts) >= 2:
                            row["region"] = parts[-1]
                    row["country"] = "United States"

                date_el = item.select_one(".date, td.date, time")
                if date_el:
                    try:
                        pd_date = pd.to_datetime(date_el.get_text(strip=True), errors="coerce")
                        if pd_date is not pd.NaT:
                            row["posting_date"] = pd_date.strftime("%Y-%m-%d")
                            row["year"] = pd_date.year
                    except Exception:
                        pass

                if row["title"]:
                    rows.append(row)

            self.sleep()

        logger.info(f"[{self.source_name}] collected {len(rows)} raw listings")
        return self.to_dataframe(rows)
