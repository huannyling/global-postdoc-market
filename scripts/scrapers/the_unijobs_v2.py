"""
THE Unijobs scraper v2 — adds detail-page fetching for posting_date and full_text.

Fixes vs. v1:
- Fetches each job's detail page to extract:
    posting_date  via og:article:published_time meta tag  (was always null in v1)
    year          derived from posting_date
    full_text     job description body (if available)
    contract_type from DL "Contract Type"
    closing_date  from DL "Closing date"
- Only fetches detail pages for records passing the postdoc/research_fellow title filter
- Salary: combined from listing-page salary_text + detail DL (same value, but more reliable)
"""
from __future__ import annotations

import re
from datetime import datetime

from scripts.scrapers.base import BaseJobScraper, JobRecord
from scripts.scrapers.the_unijobs import TheUnijobsScraper, _BASE, _PAGE_URL

# Re-use the location parser from v1
_v1 = TheUnijobsScraper()

# Postdoc / research_fellow filter
_POSTDOC_RE = re.compile(
    r"\bpostdoc\b|\bpostdoctoral\b|\bpost-doc\b|\bpost\s+doc\b|"
    r"\bpost-doctoral\b|\bpost\s+doctoral\b|"
    r"\bresearch\s+fellow\b|\bresearch\s+associate\b|\bresearch\s+fellowship\b|"
    r"博士后|博士後",
    re.IGNORECASE,
)


class TheUnijobsScraperV2(BaseJobScraper):
    base_url        = _BASE + "/unijobs/listings/research/"
    source_name     = "the_unijobs"
    coverage_notes  = (
        "Live THE Unijobs Research listings with detail-page enrichment. "
        "Filtered to postdoc/research_fellow titles. "
        "Detail page provides posting_date (og:article:published_time) and contract_type."
    )
    collection_method           = "job_board_with_detail"
    supports_historical_archive = False

    # ── Listing-page parsing (re-uses v1 parser) ──────────────────────────────

    def _parse_page(self, soup) -> list[dict]:
        jobs = []
        for container in soup.select("div.lister__details"):
            a = container.select_one("h3 a")
            if not a:
                continue
            span  = a.select_one("span")
            title = (span or a).get_text(strip=True)
            href  = a.get("href", "").strip()
            if not href:
                continue
            # Strip query params and whitespace
            url   = _BASE + href.split("?")[0].strip()
            img   = container.select_one("img.lister__logo")
            institution = None
            if img:
                alt = img.get("alt", "")
                institution = re.sub(r"\s*logo\s*$", "", alt, flags=re.IGNORECASE).strip() or None
            loc_el = container.select_one("li.lister__meta-item--location")
            sal_el = container.select_one("li.lister__meta-item--salary")
            jobs.append({
                "title":       title,
                "url":         url,
                "institution": institution,
                "location":    loc_el.get_text(strip=True) if loc_el else None,
                "salary_text": sal_el.get_text(strip=True) if sal_el else None,
            })
        return jobs

    # ── Detail-page parsing ───────────────────────────────────────────────────

    def _fetch_detail(self, url: str) -> dict:
        """Visit detail page; return posting_date, contract_type, full_text."""
        result = {
            "posting_date":  None,
            "year":          None,
            "contract_type": None,
            "full_text":     None,
            "salary_detail": None,
            "closing_date":  None,
        }
        try:
            soup = self.get_with_retry(url)
        except Exception as exc:
            print(f"  [the_unijobs_v2] detail fetch failed {url}: {exc}")
            return result

        # Published date from og meta (most reliable source)
        pub_meta = soup.select_one("meta[property='og:article:published_time']")
        if pub_meta:
            raw_dt = pub_meta.get("content", "")
            if raw_dt:
                try:
                    dt = datetime.fromisoformat(raw_dt.replace("Z", "+00:00"))
                    result["posting_date"] = dt.strftime("%Y-%m-%d")
                    result["year"]         = dt.year
                except ValueError:
                    pass

        # Parse DL elements
        dl_data: dict[str, str] = {}
        for dl in soup.select("dl"):
            for dt, dd in zip(dl.select("dt"), dl.select("dd")):
                k = dt.get_text(strip=True)
                v = dd.get_text(" ", strip=True)
                if k:
                    dl_data[k] = v

        result["contract_type"]  = dl_data.get("Contract Type") or dl_data.get("Contract type")
        result["salary_detail"]  = dl_data.get("Salary")
        result["closing_date"]   = dl_data.get("Closing date") or dl_data.get("Closing Date")

        # Full text: THE Unijobs redesigned to MDS layout; job description is in
        # the wide content column (.mds-grid-col-lg-8), after the "Job Details" heading.
        # Fallback to any .mds-surface__inner that contains "Job Details".
        full_text = None
        for sel in [
            ".mds-grid-col-12.mds-grid-col-lg-8",
            ".mds-surface__inner",
            ".listing__body",
            ".listing__description",
        ]:
            el = soup.select_one(sel)
            if not el:
                continue
            raw = el.get_text(" ", strip=True)
            idx = raw.find("Job Details")
            if idx != -1:
                full_text = raw[idx + len("Job Details"):].strip()[:4000]
                if len(full_text) > 80:
                    break
            elif len(raw) > 200:
                full_text = raw[:4000]
                break
        result["full_text"] = full_text or None

        return result

    # ── Public interface ──────────────────────────────────────────────────────

    def scrape(
        self,
        start_date:   str       = "2024-01-01",
        end_date:     str | None = None,
        max_pages:    int        = 70,
        fetch_detail: bool       = True,
        **kwargs,
    ):
        if end_date is None:
            end_date = self.current_scrape_date()
        scrape_date = self.current_scrape_date()
        records:   list[JobRecord] = []
        seen_urls: set[str]        = set()

        for page_num in range(1, max_pages + 1):
            url = (
                _BASE + "/unijobs/listings/research/"
                if page_num == 1
                else _PAGE_URL.format(page=page_num)
            )
            try:
                soup = self.get_with_retry(url)
            except Exception as exc:
                print(f"[the_unijobs_v2] page {page_num}: {exc} — stopping")
                break

            page_jobs = self._parse_page(soup)
            if not page_jobs:
                print(f"[the_unijobs_v2] page {page_num}: no listings — done")
                break

            page_new  = 0
            all_dupes = True

            for parsed in page_jobs:
                if parsed["url"] in seen_urls:
                    continue
                all_dupes = False
                seen_urls.add(parsed["url"])

                # Postdoc/research_fellow filter
                if not _POSTDOC_RE.search(parsed["title"] or ""):
                    continue

                # Fetch detail page
                detail: dict = {}
                if fetch_detail:
                    self._rate_limit(1.5, 3.0)
                    detail = self._fetch_detail(parsed["url"])

                city, country, region, continent_region = _v1._parse_location(parsed["location"])
                salary_text = detail.get("salary_detail") or parsed["salary_text"]
                posting_date = detail.get("posting_date")
                year         = detail.get("year")

                # Date-range filter (if we have the date)
                if posting_date and posting_date < start_date:
                    continue
                if posting_date and posting_date > end_date:
                    continue

                records.append(JobRecord(
                    source           = self.source_name,
                    source_type      = "live_scrape",
                    scrape_date      = scrape_date,
                    posting_date     = posting_date,
                    year             = year,
                    title            = parsed["title"],
                    institution      = parsed["institution"],
                    city             = city,
                    country          = country,
                    region           = region,
                    continent_region = continent_region,
                    url              = parsed["url"],
                    full_text        = detail.get("full_text"),
                    salary_text      = salary_text,
                    contract_text    = None,
                    benefits_text    = None,
                    visa_text        = None,
                    responsibilities_text  = None,
                    qualifications_text    = None,
                    research_area_text     = None,
                    discipline       = None,
                    salary_raw       = salary_text,
                    salary_min       = None,
                    salary_max       = None,
                    salary_currency  = None,
                    salary_period    = None,
                    salary_listed    = salary_text is not None,
                    contract_length_months = None,
                    contract_type    = detail.get("contract_type"),
                    benefits_mentioned     = None,
                    visa_support_mentioned = None,
                ))
                page_new += 1

            print(f"[the_unijobs_v2] page {page_num}: +{page_new} postdoc records (total {len(records)})")
            if all_dupes:
                print(f"[the_unijobs_v2] all duplicates on page {page_num} — done")
                break

        print(f"[the_unijobs_v2] done — {len(records)} postdoc records with detail enrichment")
        return self.to_dataframe(records)
