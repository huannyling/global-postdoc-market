from __future__ import annotations

import re

from scripts.scrapers.base import BaseJobScraper, JobRecord

_BASE = "https://jobs.sciencecareers.org"
# AAAS/Science Careers — research jobs globally, Madgex platform
# Page 1: /jobs/   Page N: /jobs/N/   (no keyword needed — site is research-only)
_PAGE_URL = _BASE + "/jobs/{page}/"
_FIRST_URL = _BASE + "/jobs/"

# Country name → (region, continent_region)
_COUNTRY_META: dict[str, tuple[str, str]] = {
    "United States": ("North America", "Americas"),
    "Canada": ("North America", "Americas"),
    "Mexico": ("North America", "Americas"),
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
    "Brazil": ("South America", "Americas"),
}

# US/Canada province/state codes → country
_US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "DC",
}
_US_STATE_NAMES = {
    "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado",
    "Connecticut", "Delaware", "Florida", "Georgia", "Hawaii", "Idaho",
    "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky", "Louisiana",
    "Maine", "Maryland", "Massachusetts", "Michigan", "Minnesota",
    "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada",
    "New Hampshire", "New Jersey", "New Mexico", "New York",
    "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon",
    "Pennsylvania", "Rhode Island", "South Carolina", "South Dakota",
    "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington",
    "West Virginia", "Wisconsin", "Wyoming", "District of Columbia",
}
_CA_PROVINCES = {"AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"}
_CA_PROVINCE_NAMES = {
    "Alberta", "British Columbia", "Manitoba", "New Brunswick",
    "Newfoundland", "Nova Scotia", "Ontario", "Prince Edward Island",
    "Quebec", "Saskatchewan",
}
_UK_REGIONS = {
    "England", "Scotland", "Wales", "Northern Ireland",
    "Oxfordshire", "Cambridgeshire", "London", "Greater London",
    "Manchester", "West Yorkshire", "South Yorkshire", "West Midlands",
    "Hampshire", "Surrey", "Kent", "Essex", "Hertfordshire", "Buckinghamshire",
    "Nottinghamshire", "Leicestershire", "Warwickshire", "Suffolk", "Norfolk",
    "Bristol", "Edinburgh", "Glasgow", "Cardiff", "Belfast",
}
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


class ScienceCareersScraper(BaseJobScraper):
    base_url = _FIRST_URL
    source_name = "science_careers"
    coverage_notes = (
        "Live AAAS/Science Careers research job board. "
        "~260 global research/postdoc listings (primarily US, Canada, Europe). "
        "Madgex platform — same structure as THE Unijobs."
    )
    collection_method = "paginated_search"
    supports_historical_archive = False

    # ── HTML parsing (Madgex platform) ────────────────────────────────────────

    def _parse_page(self, soup) -> list[dict]:
        jobs: list[dict] = []
        for item in soup.select("li.lister__item"):
            parsed = self._parse_item(item)
            if parsed:
                jobs.append(parsed)
        return jobs

    def _parse_item(self, item) -> dict | None:
        link = item.select_one("h3.lister__header a, h2.lister__header a")
        if not link or not link.get("href"):
            return None

        span = link.select_one("span")
        title = (span or link).get_text(strip=True)
        href = link["href"].strip()
        url = _BASE + href if href.startswith("/") else href

        img = item.select_one("img.lister__logo")
        institution = None
        if img:
            alt = img.get("alt", "")
            institution = re.sub(r"\s*logo\s*$", "", alt, flags=re.IGNORECASE).strip() or None
        if not institution:
            rec_el = item.select_one("li.lister__meta-item--recruiter")
            if rec_el:
                institution = rec_el.get_text(strip=True) or None

        loc_el = item.select_one("li.lister__meta-item--location")
        location = loc_el.get_text(strip=True) if loc_el else None

        sal_el = item.select_one("li.lister__meta-item--salary")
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
        if not location:
            return None, None, None, None

        # "City, State (ISO)" format e.g. "Montréal, Quebec (CA)", "Boston, MA (US)"
        m = re.search(r"\(([A-Z]{2})\)\s*$", location.strip())
        if m:
            code = m.group(1)
            country = _ISO2_COUNTRY.get(code)
            inner = re.sub(r"\s*\([A-Z]{2}\)\s*$", "", location).strip()
            # Strip sub-region: "City, State" → city = "City"
            parts = [p.strip() for p in inner.split(",") if p.strip()]
            city = parts[0] if parts else None

            # For US: ISO code or state abbreviation in last part
            if code == "US" or (len(parts) > 1 and parts[-1].upper() in _US_STATES):
                country = "United States"
                return city, country, "North America", "Americas"
            if code == "CA" and len(parts) > 1 and parts[-1].upper() in _CA_PROVINCES:
                return city, "Canada", "North America", "Americas"
            if code == "GB":
                return city, "United Kingdom", "UK", "Europe"

            if country and country in _COUNTRY_META:
                region, continent = _COUNTRY_META[country]
                return city, country, region, continent
            return city, country, None, None

        # Comma-separated fallback
        parts = [p.strip() for p in location.split(",") if p.strip()]
        for i in range(len(parts) - 1, -1, -1):
            candidate = parts[i]
            for known in _COUNTRY_META:
                if known.lower() == candidate.lower():
                    city = parts[0] if parts[0].lower() != known.lower() else None
                    region, continent = _COUNTRY_META[known]
                    return city, known, region, continent
            if candidate.upper() in _US_STATES or candidate in _US_STATE_NAMES:
                city = parts[0] if len(parts) > 1 else None
                return city, "United States", "North America", "Americas"
            if candidate.upper() in _CA_PROVINCES or candidate in _CA_PROVINCE_NAMES:
                city = parts[0] if len(parts) > 1 else None
                return city, "Canada", "North America", "Americas"
            if candidate in _UK_REGIONS:
                city = parts[0] if len(parts) > 1 else None
                return city, "United Kingdom", "UK", "Europe"

        city = parts[0] if parts else location
        return city, None, None, None

    # ── Public interface ──────────────────────────────────────────────────────

    def scrape(
        self,
        start_date: str = "2024-01-01",
        end_date: str | None = None,
        max_pages: int = 20,
        **kwargs,
    ) -> object:
        scrape_date = self.current_scrape_date()
        records: list[JobRecord] = []
        seen_urls: set[str] = set()

        for page_num in range(1, max_pages + 1):
            url = _FIRST_URL if page_num == 1 else _PAGE_URL.format(page=page_num)
            try:
                soup = self.get_with_retry(url)
            except Exception as exc:
                print(f"[science_careers] page {page_num}: {exc} — stopping")
                break

            page_jobs = self._parse_page(soup)
            if not page_jobs:
                print(f"[science_careers] page {page_num}: no listings — done")
                break

            page_new = 0
            all_dupes = True
            for parsed in page_jobs:
                if parsed["url"] in seen_urls:
                    continue
                all_dupes = False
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
                page_new += 1

            print(f"[science_careers] page {page_num}: +{page_new} new (total {len(records)})")
            if all_dupes:
                print(f"[science_careers] all duplicates — done")
                break

        print(f"[science_careers] done — {len(records)} live records")
        return self.to_dataframe(records)
