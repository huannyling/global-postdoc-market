from __future__ import annotations

from scripts.scrapers.euro_science_jobs import EuroScienceJobsScraper
from scripts.scrapers.euraxess import EuraxessScraper
from scripts.scrapers.jobs_ac_uk import JobsAcUkScraper
from scripts.scrapers.linkedin_jobs import LinkedInJobsScraper
from scripts.scrapers.science_careers import ScienceCareersScraper
from scripts.scrapers.the_unijobs import TheUnijobsScraper


def build_scrapers() -> list[object]:
    return [
        EuraxessScraper(),
        JobsAcUkScraper(),
        TheUnijobsScraper(),
        LinkedInJobsScraper(),
        ScienceCareersScraper(),
        EuroScienceJobsScraper(),
    ]
