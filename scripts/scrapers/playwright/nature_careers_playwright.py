"""
Nature Careers Playwright scraper.

Nature Careers runs on the Madgex platform. Job listings are server-side rendered
at https://www.nature.com/naturecareers/jobs/{page}/ (20 per page, ~45 pages total).

robots.txt note: /naturecareers/jobs/search is Disallowed. This scraper only
accesses the allowed browse pages (/naturecareers/jobs/{page}/) and does NOT
invoke the search endpoint.
"""
from __future__ import annotations

import asyncio
import re
from pathlib import Path
from typing import Any

import pandas as pd
from playwright.async_api import BrowserContext, Page

from scripts.scrapers.playwright.base_playwright import (
    BasePlaywrightScraper,
    parse_location,
)

_BASE = "https://www.nature.com"
_LIST_URL = _BASE + "/naturecareers/jobs/{page}/"
_FIRST_URL = _BASE + "/naturecareers/jobs/"
_MAX_PAGES = 50  # site caps at 45; set slightly higher for safety


class NatureCareersPlaywrightScraper(BasePlaywrightScraper):
    source_name = "nature_careers_playwright"
    base_url = _FIRST_URL
    min_delay_s = 2.5
    max_delay_s = 5.0

    # ── listing-page parsing ──────────────────────────────────────────────────

    async def _parse_listing_page(self, page: Page) -> list[dict]:
        """Extract all job cards from the current listing page."""
        items = await page.query_selector_all("li.lister__item")
        jobs: list[dict] = []
        for item in items:
            try:
                link = await item.query_selector("h3.lister__header a, h2.lister__header a")
                if not link:
                    continue
                span = await item.query_selector("h3.lister__header a span, h2.lister__header a span")
                title = ((await span.inner_text()).strip() if span
                         else (await link.inner_text()).strip())
                href = (await link.get_attribute("href") or "").strip()
                url = _BASE + href if href.startswith("/") else href

                inst_el = await item.query_selector("li.lister__meta-item--recruiter")
                loc_el = await item.query_selector("li.lister__meta-item--location")
                sal_el = await item.query_selector("li.lister__meta-item--salary")

                institution = (await inst_el.inner_text()).strip() if inst_el else None
                location_raw = (await loc_el.inner_text()).strip() if loc_el else None
                salary_raw = (await sal_el.inner_text()).strip() if sal_el else None

                if not title or not url:
                    continue
                jobs.append({
                    "title": title,
                    "url": url,
                    "institution": institution,
                    "location_raw": location_raw,
                    "salary_raw": salary_raw,
                })
            except Exception:
                continue
        return jobs

    # ── detail-page parsing ───────────────────────────────────────────────────

    async def _fetch_detail(self, page: Page, url: str) -> dict:
        """
        Visit a job detail page and extract extra fields.

        Nature Careers detail pages use dt/dd pairs for metadata:
            Employer | Location | Salary | Closing date | Website
        Full job text is in the first .mds-tabs__panel__content panel.
        """
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=30000)
            await page.wait_for_timeout(1500)
        except Exception:
            return {}

        result: dict[str, str | None] = {}

        # Full text — first tab panel contains the job description
        panel = await page.query_selector(".mds-tabs__panel__content")
        if panel:
            result["full_text"] = (await panel.inner_text()).strip() or None

        # Metadata from dt/dd definition list
        dts = await page.query_selector_all("dt")
        dds = await page.query_selector_all("dd")
        for dt_el, dd_el in zip(dts, dds):
            label = (await dt_el.inner_text()).strip().lower()
            value = (await dd_el.inner_text()).strip() or None
            if label == "closing date":
                result["closing_date"] = value
            elif label == "location":
                result["location_detail"] = value
            elif label == "salary":
                result["salary_detail"] = value
            elif label in ("job type", "contract", "contract type"):
                result["contract_text"] = value
            elif label in ("discipline", "category", "field"):
                result["discipline"] = value

        return result

    # ── main scrape loop ──────────────────────────────────────────────────────

    async def _scrape(
        self,
        ctx: BrowserContext,
        max_pages: int = _MAX_PAGES,
        fetch_details: bool = False,
        pilot: bool = False,
    ) -> list[dict[str, Any]]:
        """
        Scrape Nature Careers listing pages.

        Args:
            max_pages:      Hard cap on listing pages (45 actual pages exist).
            fetch_details:  If True, visit each job detail page for full_text,
                            closing_date, etc. Slow but complete.
            pilot:          If True, stop after ~3 listing pages (~50 ads).
        """
        page = await ctx.new_page()
        scrape_dt = self.scrape_date()
        records: list[dict] = []
        seen_urls: set[str] = set()
        consecutive_empty = 0

        pilot_limit = 3 if pilot else max_pages

        for page_num in range(1, min(max_pages, pilot_limit) + 1):
            url = _FIRST_URL if page_num == 1 else _LIST_URL.format(page=page_num)
            try:
                await page.goto(url, wait_until="domcontentloaded", timeout=45000)
                await page.wait_for_timeout(2000)
            except Exception as exc:
                print(f"[nature_careers] page {page_num}: load error: {exc} — stopping")
                break

            # Dismiss cookie banner on first page
            if page_num == 1:
                await self.dismiss_cookie_banner(page)

            # Detect redirect to last page (page N > 45 → redirects to page 45)
            if page_num > 1 and f"/jobs/{page_num}/" not in page.url:
                print(f"[nature_careers] page {page_num}: redirected to {page.url} — end of listings")
                break

            listings = await self._parse_listing_page(page)
            if not listings:
                consecutive_empty += 1
                if consecutive_empty >= 2:
                    print(f"[nature_careers] page {page_num}: no listings — done")
                    break
                continue
            consecutive_empty = 0

            new_on_page = 0
            for job in listings:
                if job["url"] in seen_urls:
                    continue
                seen_urls.add(job["url"])

                city, country, region, continent = parse_location(job["location_raw"])

                detail: dict = {}
                if fetch_details:
                    detail = await self._fetch_detail(page, job["url"])
                    await self.polite_delay(1.5, 3.0)

                # Use detail-page location if available (more precise)
                loc_for_parse = detail.get("location_detail") or job["location_raw"]
                if detail.get("location_detail"):
                    city, country, region, continent = parse_location(loc_for_parse)

                # Clean URL — strip tracking params
                clean_url = re.sub(r"\?.*$", "", job["url"])

                records.append({
                    "source": self.source_name,
                    "source_type": "live_scrape",
                    "scrape_date": scrape_dt,
                    "posting_date": None,
                    "year": None,
                    "title": job["title"],
                    "institution": job["institution"],
                    "city": city,
                    "country": country,
                    "region": region,
                    "continent_region": continent,
                    "url": clean_url,
                    "salary_raw": detail.get("salary_detail") or job["salary_raw"],
                    "salary_text": detail.get("salary_detail") or job["salary_raw"],
                    "salary_listed": job["salary_raw"] is not None,
                    "location_raw": loc_for_parse,
                    "full_text": detail.get("full_text"),
                    "closing_date": detail.get("closing_date"),
                    "discipline": detail.get("discipline"),
                    "contract_text": detail.get("contract_text"),
                })
                new_on_page += 1

            print(f"[nature_careers] page {page_num}: +{new_on_page} (total {len(records)})")
            await self.polite_delay(self.min_delay_s, self.max_delay_s)

        await page.close()
        return records

    # ── public entry points ───────────────────────────────────────────────────

    def run_pilot(self, fetch_details: bool = True) -> pd.DataFrame:
        """Collect ~50 ads (3 pages) for testing. Returns DataFrame."""
        print(f"[nature_careers] starting PILOT (3 pages, fetch_details={fetch_details})")
        records = asyncio.run(self.run(max_pages=3, fetch_details=fetch_details, pilot=True))
        return self._to_dataframe(records)

    def run_full(self, fetch_details: bool = False) -> pd.DataFrame:
        """Collect all ~892 ads (~45 pages). Returns DataFrame."""
        print(f"[nature_careers] starting FULL scrape (fetch_details={fetch_details})")
        records = asyncio.run(self.run(max_pages=_MAX_PAGES, fetch_details=fetch_details))
        return self._to_dataframe(records)

    @staticmethod
    def _to_dataframe(records: list[dict]) -> pd.DataFrame:
        if not records:
            return pd.DataFrame()
        return pd.DataFrame(records)


# ── CLI runner ────────────────────────────────────────────────────────────────

def _pilot_report(df: pd.DataFrame) -> None:
    """Print extraction success rates."""
    print("\n=== Pilot extraction report ===")
    print(f"Total records: {len(df)}")
    key_fields = ["title", "institution", "country", "salary_raw", "full_text",
                  "closing_date", "discipline", "contract_text"]
    for col in key_fields:
        if col in df.columns:
            n = df[col].notna().sum()
            pct = 100 * n / max(len(df), 1)
            print(f"  {col:20s}: {n:3d}/{len(df)} ({pct:.0f}%)")


def run_pilot_and_save(
    out_dir: Path = Path("data_raw"),
    headless: bool = True,
    fetch_details: bool = True,
) -> pd.DataFrame:
    """Run pilot, save raw CSV, print report. Returns DataFrame."""
    out_dir.mkdir(exist_ok=True)
    scraper = NatureCareersPlaywrightScraper(headless=headless)
    df = scraper.run_pilot(fetch_details=fetch_details)
    if df.empty:
        print("[nature_careers] pilot returned 0 records")
        return df
    out_path = out_dir / "nature_careers_playwright.csv"
    df.to_csv(out_path, index=False)
    print(f"\n[nature_careers] pilot saved → {out_path}")
    _pilot_report(df)
    return df


def run_full_and_save(
    out_dir: Path = Path("data_raw"),
    master_csv: Path = Path("data_processed/postdoc_jobs_master_clean.csv"),
    headless: bool = True,
    fetch_details: bool = False,
) -> pd.DataFrame:
    """Run full scrape, save raw CSV, append new records to master CSV."""
    out_dir.mkdir(exist_ok=True)
    scraper = NatureCareersPlaywrightScraper(headless=headless)
    df = scraper.run_full(fetch_details=fetch_details)
    if df.empty:
        print("[nature_careers] full scrape returned 0 records")
        return df

    out_path = out_dir / "nature_careers_playwright.csv"
    df.to_csv(out_path, index=False)
    print(f"[nature_careers] raw saved → {out_path} ({len(df)} records)")

    # Append new records to master CSV
    n_appended = _append_to_master(df, master_csv)
    print(f"[nature_careers] appended {n_appended} new records to {master_csv}")
    return df


def _append_to_master(new_df: pd.DataFrame, master_path: Path) -> int:
    """Append records not already in master CSV. Returns count of new rows added."""
    if not master_path.exists():
        print(f"[nature_careers] master CSV not found at {master_path} — skipping append")
        return 0

    existing = pd.read_csv(master_path, low_memory=False)
    existing_urls = set(existing["url"].dropna().astype(str))

    # Deduplicate by URL
    new_rows = new_df[~new_df["url"].astype(str).isin(existing_urls)].copy()
    if new_rows.empty:
        return 0

    # Align columns — add missing columns as NaN
    for col in existing.columns:
        if col not in new_rows.columns:
            new_rows[col] = None
    new_rows = new_rows[[c for c in existing.columns if c in new_rows.columns]]

    combined = pd.concat([existing, new_rows], ignore_index=True)
    combined.to_csv(master_path, index=False)
    return len(new_rows)
