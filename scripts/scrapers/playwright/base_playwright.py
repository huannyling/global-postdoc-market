"""Shared async base class for Playwright-based scrapers."""
from __future__ import annotations

import asyncio
import random
from datetime import datetime
from typing import Any

from playwright.async_api import Browser, BrowserContext, Page, async_playwright

# Country → (region, continent_region)
COUNTRY_META: dict[str, tuple[str, str]] = {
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
    "Lithuania": ("Northern Europe", "Europe"),
    "Latvia": ("Northern Europe", "Europe"),
    "Slovakia": ("Eastern Europe", "Europe"),
    "Slovenia": ("Eastern Europe", "Europe"),
    "Croatia": ("Eastern Europe", "Europe"),
    "Bulgaria": ("Eastern Europe", "Europe"),
    "Serbia": ("Eastern Europe", "Europe"),
    "Australia": ("Australia/NZ", "Oceania"),
    "New Zealand": ("Australia/NZ", "Oceania"),
    "China": ("East Asia", "Asia"),
    "Japan": ("East Asia", "Asia"),
    "South Korea": ("East Asia", "Asia"),
    "Singapore": ("Southeast Asia", "Asia"),
    "Hong Kong": ("East Asia", "Asia"),
    "Taiwan": ("East Asia", "Asia"),
    "India": ("South Asia", "Asia"),
    "Israel": ("Middle East", "Middle East"),
    "Saudi Arabia": ("Middle East", "Middle East"),
    "South Africa": ("Sub-Saharan Africa", "Africa"),
    "Brazil": ("South America", "Americas"),
}

US_STATES = {
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "FL", "GA",
    "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME", "MD",
    "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH", "NJ",
    "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI", "SC",
    "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI", "WY", "DC",
}
US_STATE_NAMES = {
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
CA_PROVINCES = {"AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT"}
CA_PROVINCE_NAMES = {
    "Alberta", "British Columbia", "Manitoba", "New Brunswick",
    "Newfoundland", "Nova Scotia", "Ontario", "Prince Edward Island",
    "Quebec", "Saskatchewan",
}
UK_REGIONS = {
    "England", "Scotland", "Wales", "Northern Ireland",
    "Oxfordshire", "Cambridgeshire", "London", "Greater London",
    "Manchester", "Yorkshire", "West Midlands", "Hampshire",
    "Surrey", "Kent", "Essex", "Hertfordshire", "Buckinghamshire",
    "Nottinghamshire", "Leicestershire", "Warwickshire", "Suffolk",
    "Norfolk", "Bristol", "Edinburgh", "Glasgow", "Cardiff", "Belfast",
    "Aberdeenshire", "Berkshire", "Derbyshire", "Devon", "Dorset",
    "Durham", "Lancashire", "Lincolnshire", "Merseyside", "Middlesex",
    "Somerset", "Staffordshire", "Wiltshire", "Worcestershire",
}
ISO2_COUNTRY = {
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


def parse_location(location: str | None) -> tuple[str | None, str | None, str | None, str | None]:
    """Return (city, country, region, continent_region) from a raw location string."""
    if not location:
        return None, None, None, None

    location = location.strip()

    # ISO 2-letter code in parentheses: "Wuhan, Hubei Province, China" or "Boston, MA (US)"
    import re
    m = re.search(r"\(([A-Z]{2})\)\s*$", location)
    if m:
        code = m.group(1)
        country = ISO2_COUNTRY.get(code)
        inner = re.sub(r"\s*\([A-Z]{2}\)\s*$", "", location).strip()
        parts = [p.strip() for p in inner.split(",") if p.strip()]
        city = parts[0] if parts else None
        if code == "US" or (parts and parts[-1].upper() in US_STATES):
            return city, "United States", "North America", "Americas"
        if code == "CA" and parts and parts[-1].upper() in CA_PROVINCES:
            return city, "Canada", "North America", "Americas"
        if code == "GB":
            return city, "United Kingdom", "UK", "Europe"
        if country:
            region, continent = COUNTRY_META.get(country, (None, None))
            return city, country, region, continent
        return city, None, None, None

    parts = [p.strip() for p in location.split(",") if p.strip()]
    for i in range(len(parts) - 1, -1, -1):
        candidate = parts[i]
        for known, (region, continent) in COUNTRY_META.items():
            if known.lower() == candidate.lower():
                city = parts[0] if parts[0].lower() != known.lower() else None
                return city, known, region, continent
        if candidate.upper() in US_STATES or candidate in US_STATE_NAMES:
            city = parts[0] if len(parts) > 1 else None
            return city, "United States", "North America", "Americas"
        if candidate.upper() in CA_PROVINCES or candidate in CA_PROVINCE_NAMES:
            city = parts[0] if len(parts) > 1 else None
            return city, "Canada", "North America", "Americas"
        if candidate in UK_REGIONS:
            city = parts[0] if len(parts) > 1 else None
            return city, "United Kingdom", "UK", "Europe"

    city = parts[0] if parts else location
    return city, None, None, None


class BasePlaywrightScraper:
    source_name: str = "base"
    base_url: str = ""
    min_delay_s: float = 2.0
    max_delay_s: float = 4.0

    def __init__(self, headless: bool = True) -> None:
        self.headless = headless

    # ── helpers ───────────────────────────────────────────────────────────────

    @staticmethod
    def scrape_date() -> str:
        return datetime.utcnow().strftime("%Y-%m-%d")

    @staticmethod
    async def polite_delay(min_s: float = 2.0, max_s: float = 4.0) -> None:
        await asyncio.sleep(random.uniform(min_s, max_s))

    @staticmethod
    async def dismiss_cookie_banner(page: Page) -> None:
        """Try common cookie-consent accept/close patterns."""
        for selector in [
            'button[data-cc-action="accept"]',
            'button.cc-btn.cc-allow',
            'button[id*="accept"]',
            'button[class*="accept"]',
            'button[aria-label*="Accept"]',
        ]:
            try:
                btn = await page.query_selector(selector)
                if btn and await btn.is_visible():
                    await btn.click()
                    await page.wait_for_timeout(500)
                    return
            except Exception:
                pass
        # Fallback: remove the dialog element entirely via JS
        await page.evaluate("""
            document.querySelectorAll('dialog[data-cc-banner], .cc-banner, #onetrust-banner-sdk')
                .forEach(el => el.remove());
        """)

    @staticmethod
    async def safe_text(page: Page, selector: str, default: str | None = None) -> str | None:
        try:
            el = await page.query_selector(selector)
            if el:
                return (await el.inner_text()).strip() or default
        except Exception:
            pass
        return default

    # ── browser factory ───────────────────────────────────────────────────────

    async def _make_context(self, browser: Browser) -> BrowserContext:
        return await browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/122.0.0.0 Safari/537.36"
            ),
            viewport={"width": 1280, "height": 800},
            extra_http_headers={"Accept-Language": "en-US,en;q=0.9"},
        )

    async def run(self, **kwargs) -> list[dict[str, Any]]:
        """Launch browser, run _scrape, close browser. Returns list of record dicts."""
        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=self.headless)
            ctx = await self._make_context(browser)
            try:
                records = await self._scrape(ctx, **kwargs)
            finally:
                await browser.close()
        return records

    async def _scrape(self, ctx: BrowserContext, **kwargs) -> list[dict[str, Any]]:
        raise NotImplementedError
