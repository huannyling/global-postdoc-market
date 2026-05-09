"""
Indeed Canada Playwright scraper.

Indeed blocks all non-browser requests (Cloudflare + bot detection).
This scraper uses headless Chromium to:
  1. Navigate to ca.indeed.com with postdoc search queries
  2. Extract job cards from the rendered DOM
  3. Handle "Load more" / infinite scroll pagination
  4. Filter strictly to postdoc / research_fellow titles

Filters applied:
- Query keywords: "postdoctoral researcher", "postdoc", "research associate"
- Title regex filter (same as the rest of the pipeline)
- Geography: Canada only
"""
from __future__ import annotations

import asyncio
import re
from typing import Any

import pandas as pd
from playwright.async_api import BrowserContext, Page

from scripts.scrapers.playwright.base_playwright import BasePlaywrightScraper, parse_location

_BASE = "https://ca.indeed.com"
_SEARCH_QUERIES = [
    "postdoctoral researcher",
    "postdoc fellow",
    "research associate postdoc",
]

_POSTDOC_RE = re.compile(
    r"\bpostdoc\b|\bpostdoctoral\b|\bpost-doc\b|\bpost\s+doc\b|"
    r"\bpost-doctoral\b|\bpost\s+doctoral\b|"
    r"\bresearch\s+fellow\b|\bresearch\s+associate\b|\bresearch\s+fellowship\b",
    re.IGNORECASE,
)


class IndeedCaPlaywrightScraper(BasePlaywrightScraper):
    source_name = "indeed_ca"
    base_url    = _BASE
    min_delay_s = 3.0
    max_delay_s = 6.0

    async def _make_context(self, browser):
        """Override to use more human-like browser settings."""
        ctx = await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1366, "height": 768},
            extra_http_headers={
                "Accept-Language":  "en-CA,en;q=0.9",
                "Accept":           "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "DNT":              "1",
            },
        )
        # Add stealth JS to avoid bot detection
        await ctx.add_init_script("""
            Object.defineProperty(navigator, 'webdriver', {get: () => undefined});
            window.chrome = {runtime: {}};
        """)
        return ctx

    # ── Page parsing ──────────────────────────────────────────────────────────

    async def _extract_job_cards(self, page: Page) -> list[dict]:
        """Extract job data from all visible job cards."""
        jobs: list[dict] = []
        # Indeed job cards
        cards = await page.query_selector_all("div.job_seen_beacon, li.css-5lfssm, div[class*='cardOutline']")

        for card in cards:
            try:
                # Title
                title_el = await card.query_selector("h2.jobTitle span, a[data-jk] span, .jobTitle")
                title    = (await title_el.inner_text()).strip() if title_el else None
                if not title or not _POSTDOC_RE.search(title):
                    continue

                # URL / job key
                link_el = await card.query_selector("h2.jobTitle a, a[data-jk]")
                href    = await link_el.get_attribute("href") if link_el else None
                url     = (_BASE + href) if href and href.startswith("/") else (href or "")

                # Company
                comp_el = await card.query_selector("[data-testid='company-name'], .companyName")
                company = (await comp_el.inner_text()).strip() if comp_el else None

                # Location
                loc_el  = await card.query_selector("[data-testid='text-location'], .companyLocation")
                location = (await loc_el.inner_text()).strip() if loc_el else None

                # Salary
                sal_el  = await card.query_selector("[data-testid='attribute_snippet_testid'], .salary-snippet")
                salary  = (await sal_el.inner_text()).strip() if sal_el else None

                jobs.append({
                    "title":       title,
                    "url":         url,
                    "institution": company,
                    "location":    location,
                    "salary_raw":  salary,
                })
            except Exception:
                continue
        return jobs

    async def _scrape_query(
        self, ctx: BrowserContext, query: str, scrape_date: str
    ) -> list[dict]:
        records:   list[dict] = []
        seen_urls: set[str]   = set()
        page = await ctx.new_page()

        search_url = (
            f"{_BASE}/jobs?q={query.replace(' ', '+')}"
            f"&l=Canada&sort=date&limit=50&fromage=60"
        )
        print(f"  [indeed_ca] query='{query}'")
        try:
            await page.goto(search_url, wait_until="domcontentloaded", timeout=45_000)
        except Exception as exc:
            print(f"    page load error: {exc}")
            await page.close()
            return records

        # Dismiss cookie / consent dialogs
        await self.dismiss_cookie_banner(page)
        await page.wait_for_timeout(3000)

        page_num = 0
        while page_num < 10:  # max 10 pages of ~25 per query
            jobs = await self._extract_job_cards(page)
            new_this_page = 0
            for job in jobs:
                if job["url"] and job["url"] not in seen_urls:
                    seen_urls.add(job["url"])
                    city, country, region, continent = parse_location(job["location"] or "")
                    # Default to Canada if location parsing fails
                    if not country:
                        country    = "Canada"
                        region     = "North America"
                        continent  = "Americas"

                    records.append({
                        "source":           "indeed_ca",
                        "source_type":      "live_scrape",
                        "scrape_date":      scrape_date,
                        "posting_date":     None,
                        "year":             None,
                        "title":            job["title"],
                        "institution":      job["institution"],
                        "city":             city,
                        "country":          country,
                        "region":           region,
                        "continent_region": continent,
                        "url":              job["url"],
                        "full_text":        None,
                        "salary_text":      job["salary_raw"],
                        "salary_raw":       job["salary_raw"],
                        "salary_min":       None,
                        "salary_max":       None,
                        "salary_currency":  None,
                        "salary_period":    None,
                        "salary_listed":    job["salary_raw"] is not None,
                        "contract_type":    None,
                        "contract_length_months": None,
                        "benefits_mentioned": None,
                        "visa_support_mentioned": None,
                    })
                    new_this_page += 1

            print(f"    page {page_num + 1}: +{new_this_page} records (total {len(records)})")

            # Try to navigate to next page
            next_btn = await page.query_selector(
                'a[data-testid="pagination-page-next"], a[aria-label*="Next"], '
                '.pagination-list li:last-child a'
            )
            if not next_btn or new_this_page == 0:
                break
            try:
                await next_btn.click()
                await page.wait_for_timeout(3000)
                await page.wait_for_load_state("domcontentloaded")
            except Exception:
                break
            page_num += 1
            await self.polite_delay(self.min_delay_s, self.max_delay_s)

        await page.close()
        return records

    # ── Main entry ────────────────────────────────────────────────────────────

    async def _scrape(self, ctx: BrowserContext, **kwargs) -> list[dict]:
        scrape_date = self.scrape_date()
        all_records: list[dict] = []
        seen_urls:   set[str]   = set()

        for query in _SEARCH_QUERIES:
            recs = await self._scrape_query(ctx, query, scrape_date)
            for rec in recs:
                if rec["url"] not in seen_urls:
                    seen_urls.add(rec["url"])
                    all_records.append(rec)
            await self.polite_delay(4.0, 8.0)

        print(f"[indeed_ca] done — {len(all_records)} unique postdoc records from Canada")
        return all_records

    def scrape_sync(self) -> pd.DataFrame:
        records = asyncio.run(self.run())
        return pd.DataFrame(records) if records else pd.DataFrame()
