from __future__ import annotations

import re

from scripts.scrapers.base import BaseJobScraper, JobRecord

_BASE = "https://eurosciencejobs.com"
_SEARCH_URL = _BASE + "/jobs/postdoc"

# Country name → (region, continent_region)
_COUNTRY_META: dict[str, tuple[str, str]] = {
    "United Kingdom": ("UK", "Europe"),
    "Germany": ("Western Europe", "Europe"),
    "France": ("Western Europe", "Europe"),
    "Netherlands": ("Western Europe", "Europe"),
    "Switzerland": ("Western Europe", "Europe"),
    "Sweden": ("Northern Europe", "Europe"),
    "Denmark": ("Northern Europe", "Europe"),
    "Norway": ("Northern Europe", "Europe"),
    "Finland": ("Northern Europe", "Europe"),
    "Belgium": ("Western Europe", "Europe"),
    "Austria": ("Western Europe", "Europe"),
    "Italy": ("Southern Europe", "Europe"),
    "Spain": ("Southern Europe", "Europe"),
    "Portugal": ("Southern Europe", "Europe"),
    "Ireland": ("Western Europe", "Europe"),
    "Poland": ("Eastern Europe", "Europe"),
    "Czech Republic": ("Eastern Europe", "Europe"),
    "Hungary": ("Eastern Europe", "Europe"),
    "Cyprus": ("Southern Europe", "Europe"),
    "Greece": ("Southern Europe", "Europe"),
    "Luxembourg": ("Western Europe", "Europe"),
    "Estonia": ("Northern Europe", "Europe"),
    "Romania": ("Eastern Europe", "Europe"),
    "Lithuania": ("Northern Europe", "Europe"),
    "Latvia": ("Northern Europe", "Europe"),
    "Slovakia": ("Eastern Europe", "Europe"),
    "Slovenia": ("Eastern Europe", "Europe"),
    "Croatia": ("Eastern Europe", "Europe"),
    "Bulgaria": ("Eastern Europe", "Europe"),
    "Serbia": ("Eastern Europe", "Europe"),
    "Australia": ("Australia/NZ", "Asia-Pacific"),
    "New Zealand": ("Australia/NZ", "Asia-Pacific"),
    "United States": ("North America", "Americas"),
    "Canada": ("North America", "Americas"),
    "China": ("East Asia", "Asia-Pacific"),
    "Japan": ("East Asia", "Asia-Pacific"),
    "South Korea": ("East Asia", "Asia-Pacific"),
    "Singapore": ("Southeast Asia", "Asia-Pacific"),
    "Hong Kong": ("East Asia", "Asia-Pacific"),
    "Taiwan": ("East Asia", "Asia-Pacific"),
    "India": ("South Asia", "Asia-Pacific"),
    "Israel": ("Middle East", "Middle East & Africa"),
    "Saudi Arabia": ("Middle East", "Middle East & Africa"),
    "South Africa": ("Sub-Saharan Africa", "Middle East & Africa"),
}


class EuroScienceJobsScraper(BaseJobScraper):
    base_url = _SEARCH_URL
    source_name = "euro_science_jobs"
    coverage_notes = (
        "Live EuroScienceJobs postdoc listings. "
        "~100 European research/postdoc positions per scrape. "
        "Primarily Northern/Western Europe."
    )
    collection_method = "single_page_listing"
    supports_historical_archive = False

    # ── HTML parsing ──────────────────────────────────────────────────────────

    def _parse_page(self, soup) -> list[dict]:
        jobs: list[dict] = []
        ul = soup.select_one("ul.searchList")
        if not ul:
            return jobs

        for li in ul.find_all("li", recursive=False):
            parsed = self._parse_item(li)
            if parsed:
                jobs.append(parsed)
        return jobs

    def _parse_item(self, li) -> dict | None:
        # Title + URL from the job_display link
        link = li.select_one('a[href*="/job_display/"]')
        if not link:
            return None

        href = link.get("href", "").strip()
        url = _BASE + href if href.startswith("/") else href

        # Title: from img alt or inner span
        img = link.select_one("img")
        title = None
        if img:
            title = img.get("alt", "").strip() or None
        if not title:
            span = link.select_one("span")
            title = span.get_text(strip=True) if span else link.get_text(strip=True)

        # Try to get title from a separate title element (some listings use a sibling element)
        if not title or len(title) < 5:
            title_el = li.select_one("h2 a, h3 a, .job-title, .jobTitle")
            if title_el:
                title = title_el.get_text(strip=True)

        # Institution
        inst_el = li.select_one(".companyName")
        institution = inst_el.get_text(strip=True) if inst_el else None

        # Location — "City, Country" format
        loc_el = li.select_one(".location")
        location = loc_el.get_text(strip=True) if loc_el else None

        # Salary
        sal_el = li.select_one(".salary")
        salary_text = sal_el.get_text(strip=True) if sal_el else None

        if not title:
            return None

        return {
            "title": title,
            "url": url,
            "institution": institution,
            "location": location,
            "salary_text": salary_text,
        }

    # ── Location parsing ──────────────────────────────────────────────────────

    def _parse_location(
        self, location: str | None
    ) -> tuple[str | None, str | None, str | None, str | None]:
        if not location:
            return None, None, None, None

        parts = [p.strip() for p in location.split(",") if p.strip()]
        for i in range(len(parts) - 1, -1, -1):
            candidate = parts[i]
            for known in _COUNTRY_META:
                if known.lower() == candidate.lower():
                    city = parts[0] if parts[0].lower() != known.lower() else None
                    region, continent = _COUNTRY_META[known]
                    return city, known, region, continent

        city = parts[0] if parts else location
        return city, None, None, None

    # ── Public interface ──────────────────────────────────────────────────────

    def scrape(
        self,
        start_date: str = "2024-01-01",
        end_date: str | None = None,
        **kwargs,
    ) -> object:
        scrape_date = self.current_scrape_date()
        records: list[JobRecord] = []
        seen_urls: set[str] = set()

        try:
            soup = self.get_with_retry(_SEARCH_URL)
        except Exception as exc:
            print(f"[euro_science_jobs] fetch failed: {exc}")
            return self.to_dataframe(records)

        page_jobs = self._parse_page(soup)
        print(f"[euro_science_jobs] fetched {len(page_jobs)} listings")

        for parsed in page_jobs:
            if not parsed["url"] or parsed["url"] in seen_urls:
                continue
            seen_urls.add(parsed["url"])

            city, country, region, continent_region = self._parse_location(parsed["location"])

            records.append(
                JobRecord(
                    source=self.source_name,
                    source_type="live_scrape",
                    scrape_date=scrape_date,
                    posting_date=None,
                    year=None,
                    title=parsed["title"],
                    institution=parsed["institution"],
                    city=city,
                    country=country,
                    region=region,
                    continent_region=continent_region,
                    url=parsed["url"],
                    full_text=None,
                    salary_text=parsed["salary_text"],
                    contract_text=None,
                    benefits_text=None,
                    visa_text=None,
                    responsibilities_text=None,
                    qualifications_text=None,
                    research_area_text=None,
                    discipline=None,
                    salary_raw=parsed["salary_text"],
                    salary_min=None,
                    salary_max=None,
                    salary_currency=None,
                    salary_period=None,
                    salary_listed=parsed["salary_text"] is not None,
                    contract_length_months=None,
                    contract_type=None,
                    benefits_mentioned=None,
                    visa_support_mentioned=None,
                )
            )

        print(f"[euro_science_jobs] done — {len(records)} live records")
        return self.to_dataframe(records)
