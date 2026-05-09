from __future__ import annotations

import re

from scripts.scrapers.base import BaseJobScraper, JobRecord

_BASE = "https://www.timeshighereducation.com"
# Research category: ~1300 global academic research/postdoc listings, 20 per page
_PAGE_URL = _BASE + "/unijobs/listings/research/{page}/"

# ISO 2-letter country codes → country name (for "(AT)", "(CY)" etc.)
_ISO2_COUNTRY: dict[str, str] = {
    "AT": "Austria", "AU": "Australia", "BE": "Belgium", "BR": "Brazil",
    "CA": "Canada", "CH": "Switzerland", "CN": "China", "CY": "Cyprus",
    "CZ": "Czech Republic", "DE": "Germany", "DK": "Denmark", "EE": "Estonia",
    "ES": "Spain", "FI": "Finland", "FR": "France", "GB": "United Kingdom",
    "GR": "Greece", "HK": "Hong Kong", "HU": "Hungary", "IE": "Ireland",
    "IL": "Israel", "IN": "India", "IT": "Italy", "JP": "Japan",
    "KR": "South Korea", "LU": "Luxembourg", "MX": "Mexico", "NL": "Netherlands",
    "NO": "Norway", "NZ": "New Zealand", "PL": "Poland", "PT": "Portugal",
    "RO": "Romania", "SE": "Sweden", "SG": "Singapore", "TW": "Taiwan",
    "UK": "United Kingdom", "US": "United States", "ZA": "South Africa",
}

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
    "Australia": ("Australia/NZ", "Asia-Pacific"),
    "New Zealand": ("Australia/NZ", "Asia-Pacific"),
    "United States": ("North America", "Americas"),
    "Canada": ("North America", "Americas"),
    "Mexico": ("North America", "Americas"),
    "Brazil": ("South America", "Americas"),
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


class TheUnijobsScraper(BaseJobScraper):
    base_url = _BASE + "/unijobs/listings/research/"
    source_name = "the_unijobs"
    coverage_notes = (
        "Live Times Higher Education Unijobs Research listings. "
        "~1300 global academic research/postdoc positions. No posting dates available."
    )
    collection_method = "job_board"
    supports_historical_archive = False

    # ── HTML parsing ──────────────────────────────────────────────────────────

    def _parse_page(self, soup) -> list[dict]:
        """Return parsed jobs from a listings page using div.lister__details containers."""
        jobs: list[dict] = []
        for container in soup.select("div.lister__details"):
            parsed = self._parse_job(container)
            if parsed:
                jobs.append(parsed)
        return jobs

    def _parse_job(self, container) -> dict | None:
        a = container.select_one("h3 a")
        if not a:
            return None

        span = a.select_one("span")
        title = (span or a).get_text(strip=True)
        href = a.get("href", "").strip()
        if not href:
            return None
        url = _BASE + href if href.startswith("/") else href

        # Institution from logo img alt attribute
        img = container.select_one("img.lister__logo")
        institution = None
        if img:
            alt = img.get("alt", "")
            institution = re.sub(r"\s*logo\s*$", "", alt, flags=re.IGNORECASE).strip() or None

        # Location from meta list item
        loc_el = container.select_one("li.lister__meta-item--location")
        location = loc_el.get_text(strip=True) if loc_el else None

        # Salary from meta list item
        sal_el = container.select_one("li.lister__meta-item--salary")
        salary_text = sal_el.get_text(strip=True) if sal_el else None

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
        """Return (city, country, region, continent_region) from a location string."""
        if not location:
            return None, None, None, None

        # Check for ISO 2-letter code in parentheses: "Vienna (AT)", "Nicosia (CY)"
        m = re.search(r"\(([A-Z]{2})\)\s*$", location.strip())
        if m:
            code = m.group(1)
            country = _ISO2_COUNTRY.get(code)
            city = re.sub(r"\s*\([A-Z]{2}\)\s*$", "", location).strip() or None
            # Strip sub-region in parentheses too: "Vienna (Landbezirke) (AT)"
            if city:
                city = re.sub(r"\s*\([^)]+\)\s*$", "", city).strip() or None
            if country:
                region, continent = _COUNTRY_META.get(country, (None, None))
                return city, country, region, continent
            return city, None, None, None

        # Parse comma-separated: last part is usually country
        parts = [p.strip() for p in location.split(",") if p.strip()]

        # Try to match known countries from the end
        for i in range(len(parts) - 1, -1, -1):
            candidate = parts[i]
            # Direct match in _COUNTRY_META
            if candidate in _COUNTRY_META:
                country = candidate
                city = parts[0] if parts[0] != candidate else None
                region, continent = _COUNTRY_META[country]
                return city, country, region, continent
            # Case-insensitive match
            for known in _COUNTRY_META:
                if known.lower() == candidate.lower():
                    country = known
                    city = parts[0] if parts[0].lower() != known.lower() else None
                    region, continent = _COUNTRY_META[country]
                    return city, country, region, continent

        # No country found: just use first part as city
        city = parts[0] if parts else location
        return city, None, None, None

    # ── Public interface ──────────────────────────────────────────────────────

    def scrape(
        self,
        start_date: str = "2024-01-01",
        end_date: str | None = None,
        max_pages: int = 70,
        **kwargs,
    ) -> object:
        scrape_date = self.current_scrape_date()
        records: list[JobRecord] = []
        seen_urls: set[str] = set()

        for page_num in range(1, max_pages + 1):
            url = (
                _BASE + "/unijobs/listings/research/"
                if page_num == 1
                else _PAGE_URL.format(page=page_num)
            )
            try:
                soup = self.get_with_retry(url)
            except Exception as exc:
                print(f"[the_unijobs] page {page_num}: {exc} — stopping")
                break

            page_jobs = self._parse_page(soup)
            if not page_jobs:
                print(f"[the_unijobs] page {page_num}: no listings — done")
                break

            page_new = 0
            all_dupes = True
            for parsed in page_jobs:
                if parsed["url"] in seen_urls:
                    continue
                all_dupes = False
                seen_urls.add(parsed["url"])

                city, country, region, continent_region = self._parse_location(parsed["location"])
                salary_text = parsed["salary_text"]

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
                        salary_text=salary_text,
                        contract_text=None,
                        benefits_text=None,
                        visa_text=None,
                        responsibilities_text=None,
                        qualifications_text=None,
                        research_area_text=None,
                        discipline=None,
                        salary_raw=salary_text,
                        salary_min=None,
                        salary_max=None,
                        salary_currency=None,
                        salary_period=None,
                        salary_listed=salary_text is not None,
                        contract_length_months=None,
                        contract_type=None,
                        benefits_mentioned=None,
                        visa_support_mentioned=None,
                    )
                )
                page_new += 1

            print(f"[the_unijobs] page {page_num}: +{page_new} new (total {len(records)})")
            if all_dupes:
                print(f"[the_unijobs] all duplicates on page {page_num} — done")
                break

        print(f"[the_unijobs] done — {len(records)} live records")
        return self.to_dataframe(records)
