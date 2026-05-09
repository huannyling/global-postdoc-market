from __future__ import annotations

import re
from datetime import datetime

from scripts.scrapers.base import BaseJobScraper, JobRecord

_BASE = "https://www.jobs.ac.uk"
# Category URL — Research & Fellowships: ~2400 jobs, no keyword fragmentation
_CATEGORY_URL = (
    _BASE + "/search/"
    "?type%5B%5D=Research+%26+Fellowships"
    "&sort=date_posted.desc&startIndex={start_index}"
)
# Supplementary keyword searches to catch postdoc listings outside the category
_KEYWORD_URL = (
    _BASE + "/search/"
    "?keywords={keywords}&sort=date_posted.desc&startIndex={start_index}"
)
_EXTRA_KEYWORDS = ["postdoctoral researcher", "postdoc", "research scientist"]
_PAGE_SIZE = 25


class JobsAcUkScraper(BaseJobScraper):
    base_url = _BASE + "/search/postdoctoral"
    source_name = "jobs_ac_uk"
    coverage_notes = (
        "Live jobs.ac.uk search. Primary: Research & Fellowships category (~2400 jobs). "
        "Supplementary: extra keyword searches for postdoc listings outside that category."
    )
    collection_method = "job_board"
    supports_historical_archive = False

    # ── HTML parsing ──────────────────────────────────────────────────────────

    def _direct_div_text(self, item, label: str) -> str | None:
        """Return stripped text of the direct-child <div> that starts with *label*."""
        for div in item.select(".j-search-result__text > div"):
            t = " ".join(div.get_text().split())
            if t.startswith(label):
                return t
        return None

    def _parse_date_no_year(self, text: str) -> str | None:
        """Parse 'DD Mon' (no year) by appending the current year."""
        m = re.search(r"\b(\d{1,2}\s+\w{3,9})\b", text.strip())
        if not m:
            return self.parse_date_text(text)
        candidate = m.group(1)
        year = datetime.now().year
        for fmt in ["%d %b %Y", "%d %B %Y"]:
            try:
                d = datetime.strptime(f"{candidate} {year}", fmt)
                if d > datetime.now():
                    d = d.replace(year=year - 1)
                return d.strftime("%Y-%m-%d")
            except ValueError:
                continue
        return self.parse_date_text(text)

    def _parse_job(self, item) -> dict | None:
        link = item.select_one(".j-search-result__text > a")
        if not link:
            return None

        title = link.get_text(strip=True)
        href = link.get("href", "")
        url = _BASE + href if href.startswith("/") else href
        if not url:
            return None

        institution = None
        inst_el = item.select_one(".j-search-result__employer b")
        if inst_el:
            institution = inst_el.get_text(strip=True) or None

        city = None
        loc_text = self._direct_div_text(item, "Location:")
        if loc_text:
            city = loc_text.replace("Location:", "").strip() or None

        salary_text = None
        sal_el = item.select_one(".j-search-result__info")
        if sal_el:
            salary_text = " ".join(sal_el.get_text().split()) or None

        posting_date = None
        date_text = self._direct_div_text(item, "Date Placed:")
        if date_text:
            raw_date = date_text.replace("Date Placed:", "").strip()
            posting_date = self._parse_date_no_year(raw_date)

        return {
            "title": title,
            "url": url,
            "institution": institution,
            "city": city,
            "salary_text": salary_text,
            "posting_date": posting_date,
        }

    # ── Scraping helpers ──────────────────────────────────────────────────────

    def _scrape_url_template(
        self,
        url_template: str,
        label: str,
        start_date: str,
        end_date: str,
        seen_urls: set[str],
        max_pages: int,
    ) -> list[JobRecord]:
        scrape_date = self.current_scrape_date()
        records: list[JobRecord] = []

        for page in range(max_pages):
            start_index = page * _PAGE_SIZE
            url = url_template.format(start_index=start_index)
            try:
                soup = self.get_with_retry(url)
            except Exception as exc:
                print(f"  [jobs_ac_uk/{label}] startIndex={start_index}: {exc} — stopping")
                break

            items = soup.select(".j-search-result__result")
            if not items:
                print(f"  [jobs_ac_uk/{label}] startIndex={start_index}: no results — done")
                break

            stop_after = False
            page_new = 0
            all_dupes = True
            for item in items:
                parsed = self._parse_job(item)
                if parsed is None:
                    continue
                if parsed["url"] in seen_urls:
                    continue
                all_dupes = False
                seen_urls.add(parsed["url"])

                pd_str = parsed["posting_date"]
                if pd_str and pd_str < start_date:
                    stop_after = True
                    continue
                if pd_str and pd_str > end_date:
                    continue

                salary_text = parsed["salary_text"]
                year = int(pd_str[:4]) if pd_str else None
                records.append(
                    JobRecord(
                        source=self.source_name,
                        source_type="live_scrape",
                        scrape_date=scrape_date,
                        posting_date=pd_str,
                        year=year,
                        title=parsed["title"],
                        institution=parsed["institution"],
                        city=parsed["city"],
                        country="United Kingdom",
                        region="UK",
                        continent_region="Europe",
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
                        salary_currency="GBP",
                        salary_period=None,
                        salary_listed=salary_text is not None,
                        contract_length_months=None,
                        contract_type=None,
                        benefits_mentioned=None,
                        visa_support_mentioned=None,
                    )
                )
                page_new += 1

            print(
                f"  [jobs_ac_uk/{label}] startIndex={start_index}: "
                f"+{page_new} new (total so far {len(records)})"
            )
            if stop_after or all_dupes:
                break

        return records

    # ── Public interface ──────────────────────────────────────────────────────

    def scrape(
        self,
        start_date: str = "2024-01-01",
        end_date: str | None = None,
        max_pages: int = 100,
        **kwargs,
    ) -> object:
        if end_date is None:
            end_date = self.current_scrape_date()

        seen_urls: set[str] = set()
        all_records: list[JobRecord] = []

        # Primary: category-based search (Research & Fellowships)
        print("[jobs_ac_uk] source='Research & Fellowships category'")
        recs = self._scrape_url_template(
            _CATEGORY_URL, "category", start_date, end_date, seen_urls, max_pages
        )
        all_records.extend(recs)

        # Supplementary: keyword searches for anything not in that category
        for keyword in _EXTRA_KEYWORDS:
            print(f"[jobs_ac_uk] keyword='{keyword}'")
            kw_url = _KEYWORD_URL.format(
                keywords=keyword.replace(" ", "+"), start_index="{start_index}"
            )
            recs = self._scrape_url_template(
                kw_url, keyword, start_date, end_date, seen_urls, max_pages
            )
            all_records.extend(recs)

        print(f"[jobs_ac_uk] done — {len(all_records)} unique live records")
        return self.to_dataframe(all_records)
