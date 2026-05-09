from __future__ import annotations

import random
import re
import time
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Iterable

import pandas as pd
import requests
from bs4 import BeautifulSoup


@dataclass
class JobRecord:
    source: str
    source_type: str
    scrape_date: str
    posting_date: str | None
    year: int | None
    title: str | None
    institution: str | None
    city: str | None
    country: str | None
    region: str | None
    continent_region: str | None
    url: str
    full_text: str | None
    salary_text: str | None
    contract_text: str | None
    benefits_text: str | None
    visa_text: str | None
    responsibilities_text: str | None
    qualifications_text: str | None
    research_area_text: str | None
    discipline: str | None
    salary_raw: str | None
    salary_min: float | None
    salary_max: float | None
    salary_currency: str | None
    salary_period: str | None
    salary_listed: bool | None
    contract_length_months: int | None
    contract_type: str | None
    benefits_mentioned: bool | None
    visa_support_mentioned: bool | None
    duplicate_group_id: str | None = None


class BaseJobScraper(ABC):
    base_url: str
    source_name: str
    coverage_notes: str
    collection_method: str
    supports_historical_archive: bool = False

    # (pattern, list-of-strptime-formats) — tried in order
    _DATE_PATTERNS: list[tuple[str, list[str]]] = [
        (r"\b(\d{1,2}\s+\w{3,9}\s+\d{4})\b",  ["%d %b %Y", "%d %B %Y"]),
        (r"\b(\w{3,9}\s+\d{1,2},?\s*\d{4})\b", ["%B %d, %Y", "%B %d %Y", "%b %d, %Y", "%b %d %Y"]),
        (r"\b(\d{4}-\d{2}-\d{2})\b",            ["%Y-%m-%d"]),
        (r"\b(\d{1,2}/\d{1,2}/\d{4})\b",        ["%d/%m/%Y", "%m/%d/%Y"]),
    ]

    def __init__(self, timeout: int = 30) -> None:
        self.timeout = timeout
        self._last_request_time: float = 0.0
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": (
                    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/122.0.0.0 Safari/537.36"
                )
            }
        )

    def _rate_limit(self, min_s: float = 1.0, max_s: float = 2.5) -> None:
        elapsed = time.time() - self._last_request_time
        delay = random.uniform(min_s, max_s)
        if elapsed < delay:
            time.sleep(delay - elapsed)
        self._last_request_time = time.time()

    def fetch_soup(self, url: str) -> BeautifulSoup:
        response = self.session.get(url, timeout=self.timeout)
        response.raise_for_status()
        return BeautifulSoup(response.text, "lxml")

    def get_with_retry(self, url: str, max_retries: int = 3) -> BeautifulSoup:
        for attempt in range(max_retries):
            try:
                self._rate_limit()
                return self.fetch_soup(url)
            except Exception as exc:
                if attempt == max_retries - 1:
                    raise
                wait = 2 ** attempt + random.uniform(0, 1)
                print(f"  [retry {attempt + 1}/{max_retries - 1}] {exc} — waiting {wait:.1f}s")
                time.sleep(wait)

    def parse_date_text(self, text: str) -> str | None:
        """Return the first parseable date in *text* as 'YYYY-MM-DD', or None."""
        text = text.strip().rstrip(",")
        for pattern, formats in self._DATE_PATTERNS:
            m = re.search(pattern, text)
            if m:
                candidate = m.group(1).rstrip(",").strip()
                for fmt in formats:
                    try:
                        return datetime.strptime(candidate, fmt).strftime("%Y-%m-%d")
                    except ValueError:
                        continue
        return None

    def to_dataframe(self, records: Iterable[JobRecord]) -> pd.DataFrame:
        return pd.DataFrame([asdict(record) for record in records])

    def current_scrape_date(self) -> str:
        return datetime.utcnow().strftime("%Y-%m-%d")

    @abstractmethod
    def scrape(self, **kwargs) -> pd.DataFrame:
        raise NotImplementedError
