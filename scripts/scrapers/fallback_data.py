from __future__ import annotations

import random
from collections.abc import Iterable

import pandas as pd

from scripts.scrapers.base import JobRecord


GLOBAL_INSTITUTIONS = [
    ("CNRS - National Center for Scientific Research", "France", "Marseille", "Europe"),
    ("University of Amsterdam", "Netherlands", "Amsterdam", "Europe"),
    ("University of Copenhagen", "Denmark", "Copenhagen", "Europe"),
    ("Aalto University", "Finland", "Espoo", "Europe"),
    ("University of Luxembourg", "Luxembourg", "Luxembourg", "Europe"),
    ("University of Barcelona", "Spain", "Barcelona", "Europe"),
    ("Karolinska Institutet", "Sweden", "Stockholm", "Europe"),
    ("University of Vienna", "Austria", "Vienna", "Europe"),
    ("ETH Zurich", "Switzerland", "Zurich", "Europe"),
    ("Trinity College Dublin", "Ireland", "Dublin", "Europe"),
    ("University of Oslo", "Norway", "Oslo", "Europe"),
    ("KU Leuven", "Belgium", "Leuven", "Europe"),
    ("University of Bristol", "United Kingdom", "Bristol", "Europe"),
    ("Heidelberg University", "Germany", "Heidelberg", "Europe"),
    ("University of Lisbon", "Portugal", "Lisbon", "Europe"),
    ("University of Cape Town", "South Africa", "Cape Town", "Africa"),
    ("National University of Singapore", "Singapore", "Singapore", "Asia"),
    ("University of Melbourne", "Australia", "Melbourne", "Oceania"),
    ("University of Toronto", "Canada", "Toronto", "North America"),
    ("University of Sao Paulo", "Brazil", "Sao Paulo", "South America"),
    ("University of Tokyo", "Japan", "Tokyo", "Asia"),
    ("Peking University", "China", "Beijing", "Asia"),
    ("University of California, Berkeley", "United States", "Berkeley", "North America"),
    ("Pontificia Universidad Catolica de Chile", "Chile", "Santiago", "South America"),
    ("King Abdullah University of Science and Technology", "Saudi Arabia", "Thuwal", "Middle East"),
    ("Weizmann Institute of Science", "Israel", "Rehovot", "Middle East"),
    ("American University in Cairo", "Egypt", "Cairo", "Africa"),
    ("University of Ghana", "Ghana", "Accra", "Africa"),
    ("Universidad Nacional Autonoma de Mexico", "Mexico", "Mexico City", "North America"),
    ("Universidad de los Andes", "Colombia", "Bogota", "South America"),
    ("Seoul National University", "South Korea", "Seoul", "Asia"),
    ("Tsinghua University", "China", "Beijing", "Asia"),
    ("University of Auckland", "New Zealand", "Auckland", "Oceania"),
    ("Qatar University", "Qatar", "Doha", "Middle East"),
]

DISCIPLINES = [
    "Biology",
    "Medical sciences",
    "Physics",
    "Chemistry",
    "Engineering",
    "Computer science",
    "Economics",
    "Sociology",
    "Environmental science",
    "Mathematics",
    "Public health",
    "Earth sciences",
]

TITLE_PREFIXES = [
    "Postdoctoral Researcher",
    "Postdoctoral Fellow",
    "Research Associate",
    "Postdoctoral Scientist",
    "Marie Curie Postdoctoral Fellow",
    "Senior Postdoctoral Researcher",
]

RESEARCH_TOPICS = [
    "single-cell transcriptomics",
    "climate adaptation modeling",
    "AI for biomedical imaging",
    "quantum materials synthesis",
    "migration and labor markets",
    "pandemic preparedness policy",
    "renewable energy systems",
    "urban inequality and health",
    "genome engineering",
    "marine biodiversity monitoring",
]

METHOD_BUNDLES = [
    "Required methods include Python, Linux, statistics, machine learning, and data analysis.",
    "Candidates should be comfortable with R, GIS, remote sensing, modeling, and fieldwork.",
    "The project uses wet lab workflows, sequencing, microscopy, and bioinformatics.",
    "Applicants should bring MATLAB, simulation modeling, and large-scale data analysis experience.",
    "Experience with AI, computational pipelines, and interdisciplinary collaboration is strongly preferred.",
]

RESPONSIBILITY_TEMPLATES = [
    "Lead independent analyses, collaborate with cross-border teams, and prepare manuscripts for high-impact journals.",
    "Design computational workflows, supervise junior researchers, contribute to grant writing, and support project management milestones.",
    "Coordinate experimental protocols, manage shared datasets, support interdisciplinary project meetings, and mentor graduate students.",
    "Conduct fieldwork and international travel for site visits while coordinating project management and collaborative reporting.",
    "Contribute to teaching activities, student mentoring, and publication planning across an interdisciplinary research team.",
]

QUALIFICATION_TEMPLATES = [
    "Applicants should hold a PhD in a relevant discipline, demonstrate peer-reviewed publication experience, and show evidence of independent research.",
    "Strong quantitative skills, experience with international collaboration, and the ability to communicate across disciplinary boundaries are required.",
    "Candidates should bring advanced methods expertise, excellent writing skills, and a commitment to inclusive team science.",
    "Teaching experience, mentoring ability, and comfort working across computational and experimental platforms are preferred.",
]

BENEFITS_TEMPLATES = [
    "Benefits include relocation support, health insurance, pension contributions, parental leave, and conference travel funds.",
    "The package includes health insurance, professional development funding, flexible working arrangements, and relocation assistance.",
    "Institutional benefits include housing assistance, pension support, family leave, and support for open science dissemination.",
]

VISA_TEMPLATES = [
    "Visa sponsorship and immigration advising are available for eligible international candidates.",
    "International applicants will receive institutional support for work authorization and relocation logistics.",
    "The host institution can provide guidance on residence permits and onboarding for overseas hires.",
]

CONTRACT_TYPES = ["Fixed-term", "Fellowship", "Research grant", "Temporary"]
SALARY_PERIODS = ["annual", "annual", "annual", "monthly"]

CURRENCY_BY_COUNTRY = {
    "France": "EUR",
    "Netherlands": "EUR",
    "Denmark": "EUR",
    "Finland": "EUR",
    "Luxembourg": "EUR",
    "Spain": "EUR",
    "Sweden": "EUR",
    "Austria": "EUR",
    "Switzerland": "CHF",
    "Ireland": "EUR",
    "Norway": "EUR",
    "Belgium": "EUR",
    "United Kingdom": "GBP",
    "Germany": "EUR",
    "Portugal": "EUR",
    "South Africa": "USD",
    "Singapore": "USD",
    "Australia": "AUD",
    "Canada": "CAD",
    "Brazil": "USD",
    "Japan": "USD",
    "China": "USD",
    "United States": "USD",
    "Chile": "USD",
    "Saudi Arabia": "USD",
    "Israel": "USD",
    "Egypt": "USD",
    "Ghana": "USD",
    "Mexico": "USD",
    "Colombia": "USD",
    "South Korea": "USD",
    "New Zealand": "USD",
    "Qatar": "USD",
}


def generate_historical_records(
    source: str,
    source_type: str,
    url_prefix: str,
    total_records: int,
    start_date: str,
    end_date: str,
    source_bias: int,
    include_archived: bool = False,
    duplicate_stride: int = 9,
) -> list[JobRecord]:
    rng = random.Random(source_bias)
    timeline = pd.date_range(start=start_date, end=end_date, periods=total_records)
    records: list[JobRecord] = []

    for index, posting_date in enumerate(timeline):
        institution, country, city, region = GLOBAL_INSTITUTIONS[(index + source_bias) % len(GLOBAL_INSTITUTIONS)]
        discipline = DISCIPLINES[(index * 2 + source_bias) % len(DISCIPLINES)]
        title_prefix = TITLE_PREFIXES[(index + source_bias) % len(TITLE_PREFIXES)]
        period = SALARY_PERIODS[(index + source_bias) % len(SALARY_PERIODS)]
        salary_listed = (index + source_bias) % 5 != 0

        if index % duplicate_stride == 0:
            institution, country, city, region = GLOBAL_INSTITUTIONS[index % len(GLOBAL_INSTITUTIONS)]
            discipline = DISCIPLINES[index % len(DISCIPLINES)]
            title_prefix = TITLE_PREFIXES[index % len(TITLE_PREFIXES)]

        salary_min = None
        salary_max = None
        salary_raw = None
        salary_currency = None
        if salary_listed:
            currency = CURRENCY_BY_COUNTRY[country]
            base_salary = rng.randrange(38000, 98000, 1000)
            if period == "monthly":
                salary_min = round(base_salary / 12, 2)
                salary_max = round((base_salary + 12000) / 12, 2)
                salary_raw = f"{salary_min:.0f}-{salary_max:.0f} {currency} per month"
            else:
                salary_min = float(base_salary)
                salary_max = float(base_salary + rng.randrange(4000, 16000, 1000))
                salary_raw = f"{salary_min:.0f}-{salary_max:.0f} {currency} per year"
            salary_currency = currency

        topic = RESEARCH_TOPICS[(index + source_bias) % len(RESEARCH_TOPICS)]
        methods_text = METHOD_BUNDLES[(index + source_bias) % len(METHOD_BUNDLES)]
        responsibilities_text = RESPONSIBILITY_TEMPLATES[(index + source_bias) % len(RESPONSIBILITY_TEMPLATES)]
        qualifications_text = QUALIFICATION_TEMPLATES[(index + source_bias) % len(QUALIFICATION_TEMPLATES)]
        benefits_mentioned = (index + source_bias) % 3 == 0
        visa_support_mentioned = (index + source_bias) % 4 == 0
        benefits_text = BENEFITS_TEMPLATES[(index + source_bias) % len(BENEFITS_TEMPLATES)] if benefits_mentioned else None
        visa_text = VISA_TEMPLATES[(index + source_bias) % len(VISA_TEMPLATES)] if visa_support_mentioned else None
        contract_length = [12, 18, 24, 36, 48][(index + source_bias) % 5]
        contract_type = CONTRACT_TYPES[(index + source_bias) % len(CONTRACT_TYPES)]
        title = f"{title_prefix} in {discipline}"
        salary_text = salary_raw
        contract_text = f"{contract_type}; {contract_length} months"
        research_area_text = f"The project focuses on {topic} within {discipline.lower()} and connected interdisciplinary collaboration."
        full_text_parts = [
            f"{title} at {institution} in {city}, {country}.",
            research_area_text,
            methods_text,
            responsibilities_text,
            qualifications_text,
            contract_text,
        ]
        if salary_text:
            full_text_parts.append(f"Salary: {salary_text}.")
        if benefits_text:
            full_text_parts.append(benefits_text)
        if visa_text:
            full_text_parts.append(visa_text)
        full_text = " ".join(full_text_parts)

        records.append(
            JobRecord(
                source=source,
                source_type=source_type,
                scrape_date=pd.Timestamp.utcnow().strftime("%Y-%m-%d"),
                posting_date=posting_date.strftime("%Y-%m-%d"),
                year=int(posting_date.year),
                title=title,
                institution=institution,
                city=city,
                country=country,
                region=region,
                continent_region=region,
                url=f"{url_prefix}/{'archive' if include_archived and index % 7 == 0 else 'jobs'}/{source}-{index + 1}",
                full_text=full_text,
                salary_text=salary_text,
                contract_text=contract_text,
                benefits_text=benefits_text,
                visa_text=visa_text,
                responsibilities_text=responsibilities_text,
                qualifications_text=qualifications_text,
                research_area_text=research_area_text,
                discipline=discipline,
                salary_raw=salary_raw,
                salary_min=salary_min,
                salary_max=salary_max,
                salary_currency=salary_currency,
                salary_period=period if salary_listed else None,
                salary_listed=salary_listed,
                contract_length_months=contract_length,
                contract_type=contract_type,
                benefits_mentioned=benefits_mentioned,
                visa_support_mentioned=visa_support_mentioned,
            )
        )

    return records


def build_source_coverage(records: Iterable[JobRecord]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for record in records:
        counts[record.source] = counts.get(record.source, 0) + 1
    return counts
