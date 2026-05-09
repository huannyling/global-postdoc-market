from __future__ import annotations

import re

from scripts.scrapers.base import BaseJobScraper, JobRecord

_BASE = "https://euraxess.ec.europa.eu"
# offer_type=job_offer filters to ~9,136 actual job postings (excludes fellowship calls and hosting offers).
# Simple page=N pagination; keywords parameter causes 400 errors so we rely on title filtering downstream.
_SEARCH = _BASE + "/jobs/search?f%5B0%5D=offer_type%3Ajob_offer&page={page}"


class EuraxessScraper(BaseJobScraper):
    base_url = _BASE + "/jobs/search"
    source_name = "euraxess"
    coverage_notes = (
        "Live EURAXESS job search. All ~10,090 researcher listings (page=N pagination). "
        "Predominantly EU postdoc/fellowship opportunities."
    )
    collection_method = "paginated_search"
    supports_historical_archive = False

    # ── HTML parsing ──────────────────────────────────────────────────────────

    def _job_articles(self, soup):
        return soup.select("article.ecl-content-item")

    def _parse_job(self, article) -> dict | None:
        link = article.select_one("h3.ecl-content-block__title a")
        if not link or not link.get("href"):
            return None

        span = link.select_one("span")
        title = (span or link).get_text(strip=True)
        href = link["href"]
        url = _BASE + href if href.startswith("/") else href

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

        loc_div = article.select_one("div.ecl-text-standard")
        if loc_div:
            loc_text = loc_div.get_text(strip=True)
            m = re.match(r"Number of offers:\s*\d+,\s*([^,]+)", loc_text)
            if m:
                country = m.group(1).strip()

        return {
            "title": title,
            "url": url,
            "institution": institution,
            "country": country,
            "posting_date": posting_date,
        }

    # ── Public interface ──────────────────────────────────────────────────────

    def _rate_limit(self, min_s: float = 3.0, max_s: float = 5.0) -> None:
        """EURAXESS rate limit is strict — use slower requests than the base class default."""
        super()._rate_limit(min_s=min_s, max_s=max_s)

    def scrape(
        self,
        start_date: str = "2024-01-01",
        end_date: str | None = None,
        max_pages: int = 120,
        **kwargs,
    ) -> object:
        if end_date is None:
            end_date = self.current_scrape_date()

        scrape_date = self.current_scrape_date()
        records: list[JobRecord] = []
        seen_urls: set[str] = set()

        for page in range(max_pages):
            url = _SEARCH.format(page=page)
            try:
                soup = self.get_with_retry(url)
            except Exception as exc:
                print(f"[euraxess] page {page}: {exc} — stopping")
                break

            articles = self._job_articles(soup)
            if not articles:
                print(f"[euraxess] page {page}: no listings — done")
                break

            stop_after = False
            page_new = 0
            all_dupes = True
            for art in articles:
                parsed = self._parse_job(art)
                if parsed is None or parsed["url"] in seen_urls:
                    continue
                all_dupes = False
                seen_urls.add(parsed["url"])

                pd_str = parsed["posting_date"]
                if pd_str and pd_str < start_date:
                    stop_after = True
                    continue
                if pd_str and pd_str > end_date:
                    continue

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
                        city=None,
                        country=parsed["country"],
                        region=None,
                        continent_region="Europe",
                        url=parsed["url"],
                        full_text=None,
                        salary_text=None,
                        contract_text=None,
                        benefits_text=None,
                        visa_text=None,
                        responsibilities_text=None,
                        qualifications_text=None,
                        research_area_text=None,
                        discipline=None,
                        salary_raw=None,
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

            print(
                f"[euraxess] page {page}: +{page_new} in-range "
                f"(total {len(records)})"
            )
            if stop_after or all_dupes:
                break

        print(f"[euraxess] done — {len(records)} live records")
        return self.to_dataframe(records)
