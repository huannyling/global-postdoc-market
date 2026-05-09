"""
EURAXESS scraper v2 — adds detail-page fetching.

Fixes vs. v1:
- Fetches each job's detail page to extract:
    full_text (Offer Description section)
    contract_type (Type of Contract from DL)
    salary_raw (any salary text from Offer Description)
- Only fetches detail pages for records passing the postdoc/research_fellow title filter
  (saves ~70–80% of requests vs. fetching all pages)
- posting_date is already captured from listing page "Posted on" text
"""
from __future__ import annotations

import re
import time
import random

from scripts.scrapers.base import BaseJobScraper, JobRecord

_BASE   = "https://euraxess.ec.europa.eu"
_SEARCH = _BASE + "/jobs/search?f%5B0%5D=offer_type%3Ajob_offer&page={page}"

# Postdoc / research_fellow filter — applied at title level before detail fetch
_POSTDOC_RE = re.compile(
    r"\bpostdoc\b|\bpostdoctoral\b|\bpost-doc\b|\bpost\s+doc\b|"
    r"\bpost-doctoral\b|\bpost\s+doctoral\b|"
    r"\bresearch\s+fellow\b|\bresearch\s+associate\b|\bresearch\s+fellowship\b|"
    r"博士后|博士後",
    re.IGNORECASE,
)


class EuraxessScraperV2(BaseJobScraper):
    base_url        = _BASE + "/jobs/search"
    source_name     = "euraxess"
    coverage_notes  = (
        "Live EURAXESS job search with detail-page enrichment. "
        "Filtered to postdoc/research_fellow titles only. "
        "Detail page provides full_text and contract_type."
    )
    collection_method            = "paginated_search_with_detail"
    supports_historical_archive  = False

    def _rate_limit(self, min_s: float = 3.0, max_s: float = 6.0) -> None:
        super()._rate_limit(min_s=min_s, max_s=max_s)

    # ── Listing-page parsing ──────────────────────────────────────────────────

    def _job_articles(self, soup):
        return soup.select("article.ecl-content-item")

    def _parse_listing(self, article) -> dict | None:
        link = article.select_one("h3.ecl-content-block__title a")
        if not link or not link.get("href"):
            return None

        span  = link.select_one("span")
        title = (span or link).get_text(strip=True)
        href  = link["href"]
        url   = _BASE + href if href.startswith("/") else href

        institution = country = posting_date = None

        for li in article.select("ul.ecl-content-block__primary-meta-container li"):
            a = li.select_one("a")
            if a:
                institution = a.get_text(strip=True) or institution
            else:
                text = li.get_text(strip=True)
                if "Posted on" in text:
                    posting_date = self.parse_date_text(
                        re.sub(r"[Pp]osted\s+on[:\s]*", "", text)
                    )

        # Country from free-text div
        loc_div = article.select_one("div.ecl-text-standard")
        if loc_div:
            loc_text = loc_div.get_text(strip=True)
            m = re.match(r"Number of offers:\s*\d+,\s*([^,]+)", loc_text)
            if m:
                country = m.group(1).strip()

        return {
            "title":        title,
            "url":          url,
            "institution":  institution,
            "country":      country,
            "posting_date": posting_date,
        }

    # ── Detail-page parsing ───────────────────────────────────────────────────

    def _fetch_detail(self, url: str) -> dict:
        """Visit the detail page and return enriched fields."""
        result = {
            "full_text":      None,
            "salary_raw":     None,
            "contract_type":  None,
            "country_detail": None,
            "city":           None,
        }
        try:
            soup = self.get_with_retry(url)
        except Exception as exc:
            print(f"  [euraxess_v2] detail fetch failed {url}: {exc}")
            return result

        # Parse all DL elements
        dl_data: dict[str, str] = {}
        for dl in soup.select("dl"):
            for dt, dd in zip(dl.select("dt"), dl.select("dd")):
                k = dt.get_text(strip=True)
                v = dd.get_text(" ", strip=True)
                if k:
                    dl_data[k] = v

        result["contract_type"]  = dl_data.get("Type of Contract")
        result["country_detail"] = dl_data.get("Country") or dl_data.get("Country ", "")
        result["city"]           = dl_data.get("City")

        # Extract Offer Description section as full_text.
        # The page has TWO occurrences: one in the nav TOC, one as actual content.
        # Search for the second occurrence to skip the nav boilerplate.
        page_text = soup.get_text("\n", strip=True)
        offer_desc = None
        marker = "Offer Description"
        first = page_text.find(marker)
        if first != -1:
            second = page_text.find(marker, first + len(marker))
            start  = second + len(marker) if second != -1 else first + len(marker)
            tail   = page_text[start:]
            end_m  = re.search(
                r"\n(?:Where to apply|Requirements|Additional Information|Work Location)",
                tail,
            )
            offer_desc = tail[: end_m.start()].strip() if end_m else tail[:3000].strip()

        if not offer_desc or len(offer_desc) < 40:
            offer_desc = None

        result["full_text"] = offer_desc

        # Simple salary scan in page text
        sal_m = re.search(
            r"(?:salary|remuneration|stipend|allowance|EUR|€|£|\$)\s*[\d,.]+",
            page_text, re.IGNORECASE,
        )
        if sal_m:
            ctx_start = max(0, sal_m.start() - 30)
            result["salary_raw"] = page_text[ctx_start:sal_m.end() + 60].strip()

        return result

    # ── Public interface ──────────────────────────────────────────────────────

    def scrape(
        self,
        start_date: str   = "2024-01-01",
        end_date:   str | None = None,
        max_pages:  int   = 120,
        fetch_detail: bool = True,
        **kwargs,
    ):
        if end_date is None:
            end_date = self.current_scrape_date()

        scrape_date = self.current_scrape_date()
        records:   list[JobRecord] = []
        seen_urls: set[str]        = set()

        for page in range(max_pages):
            url = _SEARCH.format(page=page)
            try:
                soup = self.get_with_retry(url)
            except Exception as exc:
                print(f"[euraxess_v2] page {page}: {exc} — stopping")
                break

            articles = self._job_articles(soup)
            if not articles:
                print(f"[euraxess_v2] page {page}: no listings — done")
                break

            stop_after = False
            page_new   = 0
            all_dupes  = True

            for art in articles:
                parsed = self._parse_listing(art)
                if parsed is None or parsed["url"] in seen_urls:
                    continue
                all_dupes = False
                seen_urls.add(parsed["url"])

                # Date-range filter
                pd_str = parsed["posting_date"]
                if pd_str and pd_str < start_date:
                    stop_after = True
                    continue
                if pd_str and pd_str > end_date:
                    continue

                # Postdoc/research_fellow title filter
                if not _POSTDOC_RE.search(parsed["title"] or ""):
                    continue

                # Fetch detail page
                detail: dict = {}
                if fetch_detail:
                    self._rate_limit(2.5, 5.0)
                    detail = self._fetch_detail(parsed["url"])

                year = int(pd_str[:4]) if pd_str else None
                country = (
                    detail.get("country_detail") or parsed["country"] or None
                )

                records.append(JobRecord(
                    source           = self.source_name,
                    source_type      = "live_scrape",
                    scrape_date      = scrape_date,
                    posting_date     = pd_str,
                    year             = year,
                    title            = parsed["title"],
                    institution      = parsed["institution"],
                    city             = detail.get("city"),
                    country          = country,
                    region           = None,
                    continent_region = "Europe",
                    url              = parsed["url"],
                    full_text        = detail.get("full_text"),
                    salary_text      = None,
                    contract_text    = None,
                    benefits_text    = None,
                    visa_text        = None,
                    responsibilities_text = None,
                    qualifications_text   = None,
                    research_area_text    = None,
                    discipline       = None,
                    salary_raw       = detail.get("salary_raw"),
                    salary_min       = None,
                    salary_max       = None,
                    salary_currency  = None,
                    salary_period    = None,
                    salary_listed    = bool(detail.get("salary_raw")),
                    contract_length_months = None,
                    contract_type    = detail.get("contract_type"),
                    benefits_mentioned    = None,
                    visa_support_mentioned = None,
                ))
                page_new += 1

            print(f"[euraxess_v2] page {page}: +{page_new} postdoc records (total {len(records)})")
            if stop_after or all_dupes:
                break

        print(f"[euraxess_v2] done — {len(records)} postdoc records with detail enrichment")
        return self.to_dataframe(records)
