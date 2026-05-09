"""
Workday multi-university Playwright scraper.

Workday is a React SPA that requires a browser + CSRF token for its search API.
This scraper:
  1. Loads each university's Workday job portal in Chromium
  2. Intercepts the /jobs API call to capture the CSRF token and endpoint
  3. Uses that token to paginate through all postdoc results via the JSON API
  4. Filters strictly to postdoc / research_fellow titles

Target universities (top North American research universities on Workday):
  MIT, Yale, Johns Hopkins, Duke, Penn, Cornell, Vanderbilt, Emory,
  U Toronto, UBC, McGill, UMichigan, Columbia, Pitt

Each university entry: (tenant, site_path, display_name, country)
"""
from __future__ import annotations

import asyncio
import json
import re
from typing import Any

import pandas as pd
from playwright.async_api import BrowserContext, Page, Route, Request

from scripts.scrapers.playwright.base_playwright import (
    BasePlaywrightScraper,
    COUNTRY_META,
    parse_location,
)

# (workday_tenant, site_slug, display_name, country)
_UNIVERSITIES: list[tuple[str, str, str, str]] = [
    ("mit",          "MIT_External",          "MIT",                       "United States"),
    ("yale",         "Yale_External",         "Yale University",           "United States"),
    ("hopkinsjobs",  "ExternalJobProfile",    "Johns Hopkins University",  "United States"),
    ("duke",         "Duke_Careers",          "Duke University",           "United States"),
    ("upennstaff",   "External_Career_Site",  "University of Pennsylvania","United States"),
    ("cornell",      "CUcareer",              "Cornell University",        "United States"),
    ("vanderbilt",   "Careers",               "Vanderbilt University",     "United States"),
    ("emory",        "External",              "Emory University",          "United States"),
    ("pitt",         "External",              "University of Pittsburgh",  "United States"),
    ("columbia",     "cu_careers",            "Columbia University",       "United States"),
    ("utoronto",     "Faculty",               "University of Toronto",     "Canada"),
    ("ubc",          "ubcjobs",               "University of British Columbia", "Canada"),
    ("mcgill",       "career",                "McGill University",         "Canada"),
    ("umich",        "Career_Site",           "University of Michigan",    "United States"),
    ("washu",        "External_Career_Site",  "Washington University in St. Louis", "United States"),
    ("rwjbarnabas",  "RWJBH",                 "Rutgers University",        "United States"),
]

_WD_HOSTS = ["wd1", "wd3", "wd5", "wd10"]

_POSTDOC_RE = re.compile(
    r"\bpostdoc\b|\bpostdoctoral\b|\bpost-doc\b|\bpost\s+doc\b|"
    r"\bpost-doctoral\b|\bpost\s+doctoral\b|"
    r"\bresearch\s+fellow\b|\bresearch\s+associate\b|\bresearch\s+fellowship\b",
    re.IGNORECASE,
)


class WorkdayPlaywrightScraper(BasePlaywrightScraper):
    source_name   = "workday"
    base_url      = "https://myworkdayjobs.com"
    min_delay_s   = 2.0
    max_delay_s   = 5.0

    # ── API interception ──────────────────────────────────────────────────────

    async def _get_csrf_and_api(self, page: Page, portal_url: str) -> tuple[str, str]:
        """Load portal, intercept the first /jobs API call; return (csrf_token, api_url)."""
        captured: dict = {}

        async def handle_route(route: Route, request: Request):
            if "/jobs" in request.url and request.method == "POST":
                captured["url"]  = request.url
                captured["csrf"] = request.headers.get("x-calypso-csrf-token", "")
            await route.continue_()

        await page.route("**/wday/cxs/**", handle_route)
        try:
            await page.goto(portal_url, wait_until="networkidle", timeout=45_000)
        except Exception:
            pass
        await page.wait_for_timeout(3000)

        # Trigger a search to force an API call
        for selector in [
            'input[aria-label*="Search"]',
            'input[placeholder*="Search"]',
            'input[data-automation-id="searchBox"]',
            'input[type="search"]',
        ]:
            el = await page.query_selector(selector)
            if el:
                await el.fill("postdoctoral")
                await el.press("Enter")
                await page.wait_for_timeout(4000)
                break

        return captured.get("csrf", ""), captured.get("url", "")

    async def _search_api(self, page: Page, api_url: str, csrf: str, offset: int = 0) -> dict:
        """POST to the Workday jobs API and return the JSON response."""
        result = await page.evaluate(
            """
            async ([url, csrf, offset]) => {
                const resp = await fetch(url, {
                    method: 'POST',
                    headers: {
                        'Content-Type': 'application/json',
                        'X-Calypso-CSRF-Token': csrf,
                    },
                    body: JSON.stringify({
                        limit: 20,
                        offset: offset,
                        searchText: 'postdoctoral'
                    }),
                    credentials: 'include',
                });
                if (!resp.ok) return {error: resp.status};
                return await resp.json();
            }
            """,
            [api_url, csrf, offset],
        )
        return result if isinstance(result, dict) else {}

    # ── Record extraction ─────────────────────────────────────────────────────

    def _job_to_record(
        self, job: dict, university: str, country: str, scrape_date: str
    ) -> dict | None:
        title = job.get("title") or ""
        if not _POSTDOC_RE.search(title):
            return None

        ext_url  = job.get("externalPath") or job.get("path") or ""
        job_id   = job.get("bulletFields", [{}])[0] if job.get("bulletFields") else {}
        location = job.get("locationsText") or ""
        if not location and isinstance(job_id, str):
            location = job_id

        # Parse location
        city, loc_country, region, continent = parse_location(location)
        if not loc_country:
            loc_country    = country
            region, continent = COUNTRY_META.get(country, (None, None))

        return {
            "source":          "workday",
            "source_type":     "live_scrape",
            "scrape_date":     scrape_date,
            "posting_date":    job.get("postedOn") or None,
            "year":            None,
            "title":           title,
            "institution":     university,
            "city":            city or location,
            "country":         loc_country,
            "region":          region,
            "continent_region":continent,
            "url":             ext_url,
            "full_text":       None,
            "salary_text":     None,
            "salary_raw":      None,
            "salary_min":      None,
            "salary_max":      None,
            "salary_currency": None,
            "salary_period":   None,
            "salary_listed":   None,
            "contract_type":   None,
            "contract_length_months": None,
            "benefits_mentioned": None,
            "visa_support_mentioned": None,
        }

    # ── Per-university scrape ─────────────────────────────────────────────────

    async def _scrape_university(
        self, ctx: BrowserContext, tenant: str, site: str,
        university: str, country: str, scrape_date: str,
    ) -> list[dict]:
        records: list[dict] = []
        page    = await ctx.new_page()

        # Try multiple Workday host variants
        for host in _WD_HOSTS:
            portal_url = f"https://{tenant}.{host}.myworkdayjobs.com/{site}"
            try:
                csrf, api_url = await self._get_csrf_and_api(page, portal_url)
                if not api_url:
                    continue

                # Paginate through all results
                offset = 0
                while True:
                    data  = await self._search_api(page, api_url, csrf, offset)
                    jobs  = data.get("jobPostings") or []
                    total = data.get("total") or 0

                    if not jobs:
                        break
                    for job in jobs:
                        rec = self._job_to_record(job, university, country, scrape_date)
                        if rec:
                            records.append(rec)

                    offset += len(jobs)
                    if offset >= total or not jobs:
                        break
                    await self.polite_delay(1.0, 2.5)

                if records or offset >= 0:
                    break  # Found the right host
            except Exception as exc:
                print(f"  [workday] {university} ({host}): {exc}")

        await page.close()
        return records

    # ── Main entry ────────────────────────────────────────────────────────────

    async def _scrape(self, ctx: BrowserContext, **kwargs) -> list[dict]:
        scrape_date = self.scrape_date()
        all_records: list[dict] = []

        for tenant, site, university, country in _UNIVERSITIES:
            print(f"[workday] scraping {university} ({tenant}) …")
            try:
                recs = await self._scrape_university(
                    ctx, tenant, site, university, country, scrape_date
                )
                print(f"  → {len(recs)} postdoc records")
                all_records.extend(recs)
            except Exception as exc:
                print(f"  [workday] {university} failed: {exc}")
            await self.polite_delay(2.0, 4.0)

        return all_records

    def scrape_sync(self) -> pd.DataFrame:
        """Synchronous wrapper for use in the collection script."""
        records = asyncio.run(self.run())
        return pd.DataFrame(records) if records else pd.DataFrame()
