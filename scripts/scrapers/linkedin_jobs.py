from __future__ import annotations

import re
import time

from scripts.scrapers.base import BaseJobScraper, JobRecord

_BASE   = "https://www.linkedin.com"
# Guest job search API — no auth required, returns HTML fragments with 10 cards each
_SEARCH = (
    _BASE + "/jobs-guest/jobs/api/seeMoreJobPostings/search"
    "?keywords={keywords}&location={location}&start={start}"
)
# Guest job detail API — public endpoint, returns full job description HTML including salary
_DETAIL = _BASE + "/jobs-guest/jobs/api/jobPosting/{job_id}"

# (keywords, location) pairs — Worldwide for global, then country-specific to fill gaps
_QUERIES: list[tuple[str, str]] = [
    ("postdoctoral+researcher", "Worldwide"),
    ("postdoc+fellowship",      "Worldwide"),
    ("research+fellow+university", "Worldwide"),
    ("postdoc+scientist",       "Worldwide"),
    # Country-specific queries to balance geographic coverage
    ("postdoctoral+researcher", "Germany"),
    ("postdoctoral+researcher", "France"),
    ("postdoctoral+researcher", "Japan"),
    ("postdoctoral+researcher", "China"),
    ("postdoctoral+researcher", "Australia"),
    ("postdoctoral+researcher", "Netherlands"),
    ("postdoctoral+researcher", "Switzerland"),
    ("postdoctoral+researcher", "Sweden"),
    ("postdoctoral+researcher", "South+Korea"),
]

_PAGE_SIZE = 10  # LinkedIn returns 10 cards per request
_MAX_START = 990  # LinkedIn caps at 1000 accessible results per search

# Country name → (region, continent_region)
_COUNTRY_META: dict[str, tuple[str, str]] = {
    "United States": ("North America", "Americas"),
    "USA": ("North America", "Americas"),
    "Canada": ("North America", "Americas"),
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
    "Mexico": ("North America", "Americas"),
}

# US state abbreviations → "United States"
_US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY",
    "DC",
}

# Canadian province abbreviations
_CA_PROVINCES = {"AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"}


class LinkedInJobsScraper(BaseJobScraper):
    base_url = _BASE + "/jobs/search/"
    source_name = "linkedin_jobs"
    coverage_notes = (
        "Live LinkedIn job search via guest API. "
        "Postdoctoral/research positions worldwide. "
        "Up to ~1,000 results per keyword (LinkedIn cap), multiple keywords used."
    )
    collection_method = "paginated_search"
    supports_historical_archive = False

    # ── HTML parsing ──────────────────────────────────────────────────────────

    def _parse_page(self, soup) -> list[dict]:
        jobs: list[dict] = []
        for card in soup.select("div.base-search-card"):
            parsed = self._parse_card(card)
            if parsed:
                jobs.append(parsed)
        return jobs

    def _parse_card(self, card) -> dict | None:
        url_el = card.select_one("a.base-card__full-link")
        if not url_el or not url_el.get("href"):
            return None

        url = url_el["href"].strip()
        # Strip tracking params — keep only up to '?'
        url = url.split("?")[0] if "?" in url else url

        title_el = card.select_one("h3.base-search-card__title")
        title = title_el.get_text(strip=True) if title_el else None

        inst_el = card.select_one("h4.base-search-card__subtitle")
        institution = inst_el.get_text(strip=True) if inst_el else None

        loc_el = card.select_one(".job-search-card__location")
        location = loc_el.get_text(strip=True) if loc_el else None

        date_el = card.select_one("time")
        posting_date = None
        if date_el:
            dt_attr = date_el.get("datetime", "")
            # datetime attr is ISO format: "2026-04-23"
            if re.match(r"\d{4}-\d{2}-\d{2}", dt_attr):
                posting_date = dt_attr[:10]

        return {
            "title": title,
            "url": url,
            "institution": institution,
            "location": location,
            "posting_date": posting_date,
        }

    # ── Location parsing ──────────────────────────────────────────────────────

    def _parse_location(
        self, location: str | None
    ) -> tuple[str | None, str | None, str | None, str | None]:
        """Return (city, country, region, continent_region)."""
        if not location:
            return None, None, None, None

        parts = [p.strip() for p in location.split(",") if p.strip()]

        # Try matching from the end (most specific → general)
        for i in range(len(parts) - 1, -1, -1):
            candidate = parts[i]

            # Direct country match
            for known_country in _COUNTRY_META:
                if known_country.lower() == candidate.lower():
                    city = parts[0] if parts[0].lower() != known_country.lower() else None
                    region, continent = _COUNTRY_META[known_country]
                    return city, known_country, region, continent

            # US state abbreviation
            if candidate.upper() in _US_STATES:
                city = parts[0] if len(parts) > 1 else None
                return city, "United States", "North America", "Americas"

            # Canadian province
            if candidate.upper() in _CA_PROVINCES:
                city = parts[0] if len(parts) > 1 else None
                return city, "Canada", "North America", "Americas"

        # Fallback: use entire location as city
        city = parts[0] if parts else location
        return city, None, None, None

    # ── Rate limiting ─────────────────────────────────────────────────────────

    def _rate_limit(self, min_s: float = 2.0, max_s: float = 4.0) -> None:
        super()._rate_limit(min_s=min_s, max_s=max_s)

    # ── Detail page fetch (salary + full text) ────────────────────────────────

    @staticmethod
    def _job_id_from_url(url: str) -> str | None:
        """Extract numeric LinkedIn job ID from a job view URL."""
        m = re.search(r"-(\d{7,})(?:\?|$|/)", url)
        if not m:
            m = re.search(r"/(\d{7,})(?:\?|$|/)", url)
        return m.group(1) if m else None

    def _fetch_detail(self, job_id: str) -> dict:
        """
        Fetch the LinkedIn job detail page via the public guest API and parse
        salary_raw, full_text, and contract_text.

        Uses a longer rate-limit delay (5–8 s) than the search fetch to avoid
        triggering LinkedIn's per-IP rate limiter on bulk detail requests.
        Returns a dict; all values may be None.
        """
        self._rate_limit(min_s=5.0, max_s=8.0)
        url = _DETAIL.format(job_id=job_id)
        try:
            resp = self.session.get(url, timeout=self.timeout)
            if resp.status_code == 429:
                print(f"  [linkedin-detail] 429 — sleeping 60s")
                time.sleep(60)
                resp = self.session.get(url, timeout=self.timeout)
            if resp.status_code == 404:
                return {"full_text": None, "salary_raw": None, "contract_text": None}
            resp.raise_for_status()
        except Exception:
            return {"full_text": None, "salary_raw": None, "contract_text": None}

        from bs4 import BeautifulSoup as _BS
        soup = _BS(resp.text, "lxml")

        # Full text
        desc = (
            soup.select_one("div.description__text")
            or soup.select_one("div[class*='show-more-less-html']")
            or soup.select_one("section.description")
        )
        full_text = None
        if desc:
            ft = re.sub(r"\s{2,}", " ", desc.get_text(separator=" ", strip=True))
            full_text = ft if len(ft) >= 50 else None

        # Salary raw snippet
        salary_raw = None
        if full_text:
            m = re.search(
                r"(?:salary|pay|compensation|stipend|remuneration)"
                r"[^.\n]{0,80}?[\$€£¥][\d,. ]+(?:per\s+\w+|/\w+|annually|per\s+annum)?",
                full_text, re.IGNORECASE,
            )
            if m:
                salary_raw = m.group(0).strip()[:200]
            if not salary_raw:
                m = re.search(
                    r"[\$€£¥][\d,]+(?:\.\d{1,2})?\s*"
                    r"(?:per\s+(?:year|annum|month)|/year|/month|annually|p\.?a\.?)",
                    full_text, re.IGNORECASE,
                )
                if m:
                    start = max(0, m.start() - 20)
                    salary_raw = full_text[start: m.end() + 40].strip()[:200]

        # Contract text
        contract_text = None
        if full_text:
            m = re.search(
                r"(?:contract|appointment|duration|term)[^.\n]{0,120}?"
                r"(?:\d+\s*(?:year|month)|fixed[- ]term|permanent|temporary)",
                full_text, re.IGNORECASE,
            )
            if m:
                contract_text = m.group(0).strip()[:300]

        return {"full_text": full_text, "salary_raw": salary_raw, "contract_text": contract_text}

    # ── Fetch helper — LinkedIn returns HTML fragments ──────────────────────

    def _fetch_fragment(self, url: str) -> object:
        """Fetch a LinkedIn guest API fragment and return BeautifulSoup."""
        self._rate_limit()
        resp = self.session.get(url, timeout=self.timeout)
        if resp.status_code == 429:
            print(f"  [linkedin] 429 rate limited — sleeping 30s")
            time.sleep(30)
            resp = self.session.get(url, timeout=self.timeout)
        resp.raise_for_status()
        from bs4 import BeautifulSoup
        return BeautifulSoup(resp.text, "lxml")

    # ── Public interface ──────────────────────────────────────────────────────

    def scrape(
        self,
        start_date: str = "2024-01-01",
        end_date: str | None = None,
        **kwargs,
    ) -> object:
        if end_date is None:
            end_date = self.current_scrape_date()

        scrape_date = self.current_scrape_date()
        records: list[JobRecord] = []
        seen_urls: set[str] = set()

        for keyword, location in _QUERIES:
            kw_display = f"{keyword.replace('+', ' ')} @ {location}"
            print(f"[linkedin] query: {kw_display!r}")
            kw_new = 0
            consecutive_empty = 0

            for start in range(0, _MAX_START + _PAGE_SIZE, _PAGE_SIZE):
                url = _SEARCH.format(keywords=keyword, location=location, start=start)
                try:
                    soup = self._fetch_fragment(url)
                except Exception as exc:
                    err_str = str(exc)
                    # DNS / connection reset: wait 90s and retry once before giving up
                    if "NameResolutionError" in err_str or "ConnectionReset" in err_str or "RemoteDisconnected" in err_str:
                        print(f"[linkedin] {kw_display!r} start={start}: network error — sleeping 90s then retry")
                        time.sleep(90)
                        try:
                            soup = self._fetch_fragment(url)
                        except Exception as exc2:
                            print(f"[linkedin] {kw_display!r} start={start}: retry failed: {exc2} — stopping keyword")
                            break
                    else:
                        print(f"[linkedin] {kw_display!r} start={start}: {exc} — stopping keyword")
                        break

                page_jobs = self._parse_page(soup)
                if not page_jobs:
                    consecutive_empty += 1
                    if consecutive_empty >= 3:
                        print(f"[linkedin] {kw_display!r} start={start}: 3 empty pages — done")
                        break
                    continue
                consecutive_empty = 0

                page_new = 0
                for parsed in page_jobs:
                    if not parsed["url"] or parsed["url"] in seen_urls:
                        continue
                    seen_urls.add(parsed["url"])

                    pd_str = parsed["posting_date"]
                    if pd_str and pd_str < start_date:
                        continue
                    if pd_str and pd_str > end_date:
                        continue

                    year = int(pd_str[:4]) if pd_str else None
                    city, country, region, continent_region = self._parse_location(parsed["location"])

                    # Fetch detail page for full text and salary
                    detail: dict = {}
                    job_id = self._job_id_from_url(parsed["url"])
                    if job_id:
                        detail = self._fetch_detail(job_id)

                    records.append(
                        JobRecord(
                            source=self.source_name,
                            source_type="live_scrape",
                            scrape_date=scrape_date,
                            posting_date=pd_str,
                            year=year,
                            title=parsed["title"],
                            institution=parsed["institution"],
                            city=city,
                            country=country,
                            region=region,
                            continent_region=continent_region,
                            url=parsed["url"],
                            full_text=detail.get("full_text"),
                            salary_text=None,
                            contract_text=detail.get("contract_text"),
                            benefits_text=None,
                            visa_text=None,
                            responsibilities_text=None,
                            qualifications_text=None,
                            research_area_text=None,
                            discipline=None,
                            salary_raw=detail.get("salary_raw"),
                            salary_min=None,
                            salary_max=None,
                            salary_currency=None,
                            salary_period=None,
                            salary_listed=None,
                            contract_length_months=None,
                            contract_type=None,
                            benefits_mentioned=None,
                            visa_support_mentioned=None,
                        )
                    )
                    page_new += 1
                    kw_new += 1

                print(
                    f"[linkedin] {kw_display!r} start={start}: +{page_new} "
                    f"(q total {kw_new}, overall {len(records)})"
                )

            print(f"[linkedin] query {kw_display!r} done — {kw_new} new records")

        print(f"[linkedin] done — {len(records)} live records")
        return self.to_dataframe(records)
