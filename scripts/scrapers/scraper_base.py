"""
Base scraper class and utilities for postdoc job ad collection.
All concrete scrapers inherit from BaseScraper.
"""

import time
import random
import logging
import hashlib
import requests
from bs4 import BeautifulSoup
from abc import ABC, abstractmethod
from datetime import datetime
import pandas as pd

logger = logging.getLogger(__name__)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}

SCHEMA_COLUMNS = [
    "source", "source_type", "scrape_date", "posting_date", "year",
    "title", "institution", "city", "country", "region", "continent_region", "url",
    "full_text", "salary_text", "contract_text", "benefits_text", "visa_text",
    "salary_listed", "salary_raw", "salary_min", "salary_max", "salary_currency",
    "salary_period", "annual_salary_usd",
    "contract_length_months", "contract_type", "full_time_part_time",
    "benefits_mentioned", "health_insurance_mentioned", "pension_mentioned",
    "parental_leave_mentioned", "relocation_support_mentioned", "visa_support_mentioned",
    "publication_expectation_mentioned", "teaching_mentioned", "mentoring_mentioned",
    "grant_writing_mentioned", "project_management_mentioned", "collaboration_mentioned",
    "interdisciplinary_mentioned", "travel_mentioned", "fieldwork_mentioned",
    "skill_python", "skill_r", "skill_matlab", "skill_linux", "skill_statistics",
    "skill_machine_learning", "skill_ai", "skill_bioinformatics", "skill_sequencing",
    "skill_gis", "skill_remote_sensing", "skill_fieldwork", "skill_wet_lab",
    "skill_microscopy", "skill_modeling", "skill_data_analysis",
    "discipline", "cost_of_living_index", "adjusted_salary_usd",
    "extraction_confidence", "duplicate_group_id",
]


class BaseScraper(ABC):
    """Abstract base class for postdoc job scrapers."""

    source_name: str = "Unknown"
    source_type: str = "live_scrape"

    def __init__(self, delay_range=(1, 3), max_pages=50):
        self.delay_range = delay_range
        self.max_pages = max_pages
        self.session = requests.Session()
        self.session.headers.update(HEADERS)

    def sleep(self):
        time.sleep(random.uniform(*self.delay_range))

    def get(self, url, **kwargs):
        try:
            r = self.session.get(url, timeout=15, **kwargs)
            r.raise_for_status()
            return r
        except Exception as e:
            logger.warning(f"[{self.source_name}] GET failed: {url} — {e}")
            return None

    def soup(self, url, **kwargs):
        r = self.get(url, **kwargs)
        if r is None:
            return None
        return BeautifulSoup(r.text, "lxml")

    @abstractmethod
    def collect(self, start_date="2020-01-01", end_date="2025-12-31") -> pd.DataFrame:
        """Return a DataFrame with SCHEMA_COLUMNS."""

    def empty_row(self):
        return {col: None for col in SCHEMA_COLUMNS}

    def make_id(self, url):
        return hashlib.md5(url.encode()).hexdigest()[:12]

    def to_dataframe(self, rows):
        df = pd.DataFrame(rows)
        for col in SCHEMA_COLUMNS:
            if col not in df.columns:
                df[col] = None
        return df[SCHEMA_COLUMNS]
