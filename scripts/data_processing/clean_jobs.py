from __future__ import annotations

import hashlib
import re
from pathlib import Path

import pandas as pd

from scripts.config import CANONICAL_COLUMNS
from scripts.data_processing.cost_of_living import load_cost_of_living_data, merge_cost_of_living

DISCIPLINE_MAP = {
    "biology": "Life Sciences",
    "medical sciences": "Health and Medicine",
    "public health": "Health and Medicine",
    "physics": "Physical Sciences",
    "chemistry": "Physical Sciences",
    "engineering": "Engineering",
    "computer science": "Computer Science",
    "economics": "Economics",
    "sociology": "Social Sciences",
    "environmental science": "Environmental Sciences",
    "earth sciences": "Environmental Sciences",
    "mathematics": "Mathematics",
}

COUNTRY_MAP = {
    "uk": "United Kingdom",
    "u.k.": "United Kingdom",
    "england": "United Kingdom",
    "usa": "United States",
    "u.s.a.": "United States",
    "us": "United States",
}

REGION_MAP = {
    # Europe
    "France": "Europe", "Netherlands": "Europe", "Denmark": "Europe",
    "Finland": "Europe", "Luxembourg": "Europe", "Spain": "Europe",
    "Sweden": "Europe", "Austria": "Europe", "Switzerland": "Europe",
    "Ireland": "Europe", "Norway": "Europe", "Belgium": "Europe",
    "United Kingdom": "Europe", "Germany": "Europe", "Portugal": "Europe",
    "Italy": "Europe", "Poland": "Europe", "Czechia": "Europe",
    "Czech Republic": "Europe", "Greece": "Europe", "Hungary": "Europe",
    "Croatia": "Europe", "Romania": "Europe", "Slovakia": "Europe",
    "Slovenia": "Europe", "Estonia": "Europe", "Latvia": "Europe",
    "Lithuania": "Europe", "Cyprus": "Europe", "Malta": "Europe",
    "Serbia": "Europe", "Bulgaria": "Europe", "North Macedonia": "Europe",
    "Iceland": "Europe", "Liechtenstein": "Europe", "Montenegro": "Europe",
    "Bosnia and Herzegovina": "Europe", "Albania": "Europe",
    # Africa
    "South Africa": "Africa", "Egypt": "Africa", "Ghana": "Africa",
    "Nigeria": "Africa", "Kenya": "Africa", "Ethiopia": "Africa",
    "Morocco": "Africa", "Tanzania": "Africa", "Uganda": "Africa",
    # Asia
    "Singapore": "Asia", "Japan": "Asia", "China": "Asia",
    "South Korea": "Asia", "India": "Asia", "Taiwan": "Asia",
    "Hong Kong": "Asia", "Thailand": "Asia", "Malaysia": "Asia",
    "Pakistan": "Asia", "Bangladesh": "Asia", "Vietnam": "Asia",
    "Indonesia": "Asia", "Philippines": "Asia", "Myanmar": "Asia",
    "Cambodia": "Asia", "Sri Lanka": "Asia", "Nepal": "Asia",
    "Kazakhstan": "Asia", "Uzbekistan": "Asia",
    # Oceania
    "Australia": "Oceania", "New Zealand": "Oceania",
    # Americas
    "Canada": "North America", "United States": "North America", "Mexico": "North America",
    "Brazil": "South America", "Chile": "South America", "Colombia": "South America",
    "Argentina": "South America", "Peru": "South America", "Uruguay": "South America",
    # Middle East
    "Saudi Arabia": "Middle East", "Israel": "Middle East",
    "Qatar": "Middle East", "United Arab Emirates": "Middle East",
    "Turkey": "Middle East", "Iran": "Middle East", "Jordan": "Middle East",
    "Lebanon": "Middle East", "Kuwait": "Middle East",
}

# City → Country override for international cities commonly listed on UK job boards
CITY_COUNTRY_MAP: dict[str, str] = {
    # China / HK / Macau
    "suzhou": "China", "ningbo": "China", "fuzhou": "China",
    "beijing": "China", "shanghai": "China", "guangzhou": "China",
    "shenzhen": "China", "wuhan": "China", "chengdu": "China",
    "hong kong": "China", "macao": "China", "macau": "China",
    "guangdong province": "China",
    # Denmark
    "lyngby": "Denmark", "aarhus": "Denmark", "odense": "Denmark",
    "copenhagen": "Denmark", "aalborg": "Denmark",
    # Ireland
    "dublin": "Ireland", "limerick": "Ireland", "cork": "Ireland", "galway": "Ireland",
    # Singapore
    "singapore": "Singapore",
    # Norway
    "oslo": "Norway", "bergen": "Norway", "trondheim": "Norway",
    # Pakistan
    "lahore": "Pakistan", "karachi": "Pakistan", "islamabad": "Pakistan",
    # Netherlands
    "amsterdam": "Netherlands", "leiden": "Netherlands", "delft": "Netherlands",
    "utrecht": "Netherlands", "rotterdam": "Netherlands", "nijmegen": "Netherlands",
    "eindhoven": "Netherlands",
    # Germany
    "munich": "Germany", "berlin": "Germany", "frankfurt": "Germany",
    "hamburg": "Germany", "heidelberg": "Germany", "cologne": "Germany",
    "bonn": "Germany", "düsseldorf": "Germany", "dusseldorf": "Germany",
    # Sweden
    "stockholm": "Sweden", "gothenburg": "Sweden", "lund": "Sweden",
    "umea": "Sweden", "umeå": "Sweden", "uppsala": "Sweden",
    # Switzerland
    "zurich": "Switzerland", "lausanne": "Switzerland", "basel": "Switzerland",
    "bern": "Switzerland", "geneva": "Switzerland",
    # France
    "paris": "France", "lyon": "France", "toulouse": "France",
    "bordeaux": "France", "grenoble": "France", "montpellier": "France",
    "strasbourg": "France",
    # Belgium
    "brussels": "Belgium", "leuven": "Belgium", "ghent": "Belgium",
    # Italy
    "rome": "Italy", "milan": "Italy", "florence": "Italy",
    "bologna": "Italy", "turin": "Italy",
    # Spain
    "madrid": "Spain", "barcelona": "Spain", "valencia": "Spain",
    "seville": "Spain",
    # Japan
    "tokyo": "Japan", "kyoto": "Japan", "osaka": "Japan",
    "nagoya": "Japan", "yokohama": "Japan", "sapporo": "Japan",
    "fukuoka": "Japan",
    # South Korea
    "seoul": "South Korea", "busan": "South Korea", "daejeon": "South Korea",
    # Australia
    "sydney": "Australia", "melbourne": "Australia", "brisbane": "Australia",
    "perth": "Australia", "adelaide": "Australia", "canberra": "Australia",
    # New Zealand
    "auckland": "New Zealand", "wellington": "New Zealand",
    "christchurch": "New Zealand",
    # Canada
    "toronto": "Canada", "montreal": "Canada", "vancouver": "Canada",
    "ottawa": "Canada", "edmonton": "Canada", "calgary": "Canada",
    # United States
    "new york": "United States", "boston": "United States",
    "los angeles": "United States", "chicago": "United States",
    "san francisco": "United States", "houston": "United States",
    "philadelphia": "United States", "seattle": "United States",
    "cambridge, ma": "United States", "baltimore": "United States",
    # India
    "bangalore": "India", "bengaluru": "India", "mumbai": "India",
    "delhi": "India", "hyderabad": "India", "chennai": "India",
    "pune": "India",
    # Taiwan
    "taipei": "Taiwan", "hsinchu": "Taiwan",
}

CURRENCY_TO_USD = {
    "USD": 1.0,
    "EUR": 1.08,
    "GBP": 1.27,
    "CHF": 1.12,
    "CAD": 0.74,
    "AUD": 0.66,
}


def clean_job_dataset(raw_df: pd.DataFrame, project_root: Path | None = None) -> pd.DataFrame:
    df = raw_df.copy()
    df = ensure_columns(df)

    text_columns = [
        "source",
        "source_type",
        "title",
        "institution",
        "city",
        "country",
        "region",
        "continent_region",
        "url",
        "full_text",
        "salary_text",
        "contract_text",
        "benefits_text",
        "visa_text",
        "responsibilities_text",
        "qualifications_text",
        "research_area_text",
        "discipline",
        "salary_raw",
        "salary_currency",
        "salary_period",
        "contract_type",
    ]
    for column in text_columns:
        df[column] = df[column].fillna("Unknown").astype(str).str.strip()

    df["posting_date"] = pd.to_datetime(df["posting_date"], errors="coerce")
    df["scrape_date"] = pd.to_datetime(df["scrape_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df["year"] = df["posting_date"].dt.year
    # Keep records with no posting date (live-only sources) alongside dated records in range
    has_date = df["posting_date"].notna()
    in_range = df["posting_date"].between("2024-01-01", "2026-12-31", inclusive="both")
    df = df[~has_date | in_range].copy()

    df["country"] = df["country"].map(normalize_country)
    df["city"] = df["city"].map(normalize_city)
    # Override country using city when city unambiguously identifies a non-UK location
    df["country"] = df.apply(infer_country_from_city, axis=1)
    df["region"] = df["country"].map(REGION_MAP).fillna(df["region"]).fillna("Unknown")
    df["continent_region"] = df["region"]
    df["discipline"] = df["discipline"].map(normalize_discipline)

    bool_columns = ["salary_listed", "benefits_mentioned", "visa_support_mentioned"]
    for column in bool_columns:
        df[column] = df[column].fillna(False).astype(bool)

    df["salary_min"] = pd.to_numeric(df["salary_min"], errors="coerce")
    df["salary_max"] = pd.to_numeric(df["salary_max"], errors="coerce")
    df["contract_length_months"] = pd.to_numeric(df["contract_length_months"], errors="coerce")
    df["salary_currency"] = df["salary_currency"].str.upper()

    extracted = df.apply(parse_text_fields, axis=1, result_type="expand")
    df["salary_text"] = extracted[0]
    df["contract_text"] = extracted[1]
    df["benefits_text"] = extracted[2]
    df["visa_text"] = extracted[3]
    df["responsibilities_text"] = extracted[4]
    df["qualifications_text"] = extracted[5]
    df["research_area_text"] = extracted[6]

    parsed_salary = df.apply(parse_salary_fields, axis=1, result_type="expand")
    df["salary_min"] = parsed_salary[0]
    df["salary_max"] = parsed_salary[1]
    df["salary_currency"] = parsed_salary[2]
    df["salary_period"] = parsed_salary[3]
    df["salary_listed"] = parsed_salary[4]
    df["salary_raw"] = df["salary_raw"].where(df["salary_raw"] != "Unknown", df["salary_text"])

    df["contract_length_months"] = df.apply(parse_contract_length, axis=1)
    df["contract_type"] = df.apply(parse_contract_type, axis=1)
    df["benefits_mentioned"] = df.apply(lambda row: infer_boolean_text(row["benefits_text"], row["benefits_mentioned"]), axis=1)
    df["visa_support_mentioned"] = df.apply(lambda row: infer_boolean_text(row["visa_text"], row["visa_support_mentioned"]), axis=1)

    df["salary_annual_usd"] = df.apply(convert_salary_to_annual_usd, axis=1)

    cost_df = load_cost_of_living_data(project_root / "data_raw" if project_root else None)
    df = merge_cost_of_living(df, cost_df)
    df["salary_real_usd"] = df["salary_annual_usd"] / (df["cost_index"] / 100.0)

    df["missing_fields"] = df.apply(build_missing_fields, axis=1)
    df["field_confidence"] = df.apply(score_confidence, axis=1)
    df["duplicate_group_id"] = build_duplicate_group_ids(df)

    deduped = df.sort_values(
        ["field_confidence", "salary_listed", "source", "scrape_date"],
        ascending=[False, False, True, False],
    ).drop_duplicates(subset=["duplicate_group_id"], keep="first")

    deduped["salary_listed"] = deduped["salary_listed"].map(lambda value: "yes" if value else "no")
    deduped["benefits_mentioned"] = deduped["benefits_mentioned"].map(lambda value: "yes" if value else "no")
    deduped["visa_support_mentioned"] = deduped["visa_support_mentioned"].map(lambda value: "yes" if value else "no")
    deduped["posting_date"] = deduped["posting_date"].dt.strftime("%Y-%m-%d")

    deduped = deduped.reindex(columns=CANONICAL_COLUMNS, fill_value=pd.NA)
    return deduped.sort_values(["year", "country", "institution", "title"]).reset_index(drop=True)


def ensure_columns(df: pd.DataFrame) -> pd.DataFrame:
    expected = [
        "source",
        "source_type",
        "scrape_date",
        "posting_date",
        "year",
        "title",
        "institution",
        "city",
        "country",
        "region",
        "continent_region",
        "url",
        "full_text",
        "salary_text",
        "contract_text",
        "benefits_text",
        "visa_text",
        "responsibilities_text",
        "qualifications_text",
        "research_area_text",
        "discipline",
        "salary_raw",
        "salary_min",
        "salary_max",
        "salary_currency",
        "salary_period",
        "salary_listed",
        "contract_length_months",
        "contract_type",
        "benefits_mentioned",
        "visa_support_mentioned",
        "duplicate_group_id",
    ]
    for column in expected:
        if column not in df.columns:
            df[column] = pd.NA
    return df[expected]


def normalize_country(value: str) -> str:
    lowered = str(value).strip().lower()
    if lowered in COUNTRY_MAP:
        return COUNTRY_MAP[lowered]
    return str(value).strip().title()


def normalize_city(value: str) -> str:
    return str(value).strip().title()


def infer_country_from_city(row: pd.Series) -> str:
    """Return a more accurate country by checking city against CITY_COUNTRY_MAP."""
    current_country = str(row.get("country", "")).strip()
    city_raw = str(row.get("city", "")).strip().lower()
    # Strip common suffixes like ", Hybrid", ", On-site" etc.
    city_base = re.split(r",\s*(hybrid|on.?site|remote|university)", city_raw)[0].strip()

    # 1. Exact key lookup (for jobs.ac.uk-style city values)
    inferred = CITY_COUNTRY_MAP.get(city_base)
    if inferred:
        return inferred

    # 2. Scan each comma-separated token (handles "Canberra, ACT, Australia"-style)
    tokens = [t.strip() for t in city_base.split(",")]
    for token in tokens:
        inferred = CITY_COUNTRY_MAP.get(token)
        if inferred:
            return inferred

    # 3. Scan location for known country names (handles full-string country suffix)
    for country_name in REGION_MAP:
        if country_name.lower() in city_base:
            return country_name

    return current_country


def normalize_discipline(value: str) -> str:
    lowered = str(value).strip().lower()
    if lowered in DISCIPLINE_MAP:
        return DISCIPLINE_MAP[lowered]
    for key, normalized in DISCIPLINE_MAP.items():
        if key in lowered:
            return normalized
    return "Other / Unspecified"


def parse_text_fields(row: pd.Series) -> tuple[str, str, str, str, str, str, str]:
    full_text = clean_unknown(row.get("full_text"))
    return (
        first_known(clean_unknown(row.get("salary_text")), extract_sentence(full_text, "salary")),
        first_known(clean_unknown(row.get("contract_text")), extract_sentence(full_text, "month")),
        first_known(clean_unknown(row.get("benefits_text")), extract_sentence(full_text, "benefit")),
        first_known(clean_unknown(row.get("visa_text")), extract_sentence(full_text, "visa")),
        first_known(clean_unknown(row.get("responsibilities_text")), extract_sentence(full_text, "responsib")),
        first_known(clean_unknown(row.get("qualifications_text")), extract_sentence(full_text, "phd"), extract_sentence(full_text, "candidate")),
        first_known(clean_unknown(row.get("research_area_text")), extract_sentence(full_text, "project"), extract_sentence(full_text, "research")),
    )


def clean_unknown(value: object) -> str | None:
    text = str(value).strip()
    if not text or text.lower() == "unknown":
        return None
    return text


def first_known(*values: str | None) -> str:
    for value in values:
        if value:
            return value
    return "Unknown"


def extract_sentence(text: str | None, keyword: str) -> str | None:
    if not text:
        return None
    for sentence in re.split(r"(?<=[.!?])\s+", text):
        if keyword.lower() in sentence.lower():
            return sentence.strip()
    return None


def parse_salary_fields(row: pd.Series) -> tuple[float | None, float | None, str | None, str | None, bool]:
    salary_min = row.get("salary_min")
    salary_max = row.get("salary_max")
    salary_text = clean_unknown(row.get("salary_text"))
    salary_raw = clean_unknown(row.get("salary_raw"))
    currency = row.get("salary_currency")
    period = row.get("salary_period")

    if pd.notna(salary_min) or pd.notna(salary_max):
        parsed_currency = currency if currency != "UNKNOWN" else None
        return salary_min, salary_max, parsed_currency, normalize_salary_period(period), True

    source_text = salary_raw or salary_text
    if not source_text:
        return None, None, None, None, False

    values = re.findall(r"(\d[\d,\.]*)", source_text)
    currencies = re.findall(r"(USD|EUR|GBP|CHF|CAD|AUD)", source_text.upper())
    parsed_values = [float(value.replace(",", "")) for value in values[:2]]
    parsed_min = parsed_values[0] if parsed_values else None
    parsed_max = parsed_values[1] if len(parsed_values) > 1 else parsed_min
    parsed_currency = currencies[0] if currencies else None
    parsed_period = normalize_salary_period(source_text)
    return parsed_min, parsed_max, parsed_currency, parsed_period, parsed_min is not None


def normalize_salary_period(value: str | None) -> str | None:
    lowered = str(value).lower()
    if "month" in lowered:
        return "monthly"
    if "hour" in lowered:
        return "hourly"
    if "week" in lowered:
        return "weekly"
    if "day" in lowered:
        return "daily"
    if "year" in lowered or "annual" in lowered:
        return "annual"
    return None


def parse_contract_length(row: pd.Series) -> float | None:
    current = row.get("contract_length_months")
    if pd.notna(current):
        return current
    contract_text = clean_unknown(row.get("contract_text"))
    if not contract_text:
        return None
    match = re.search(r"(\d+)\s*month", contract_text.lower())
    return float(match.group(1)) if match else None


def parse_contract_type(row: pd.Series) -> str | None:
    current = clean_unknown(row.get("contract_type"))
    if current:
        return current
    contract_text = clean_unknown(row.get("contract_text"))
    if not contract_text:
        return None
    lowered = contract_text.lower()
    for label in ["Fixed-term", "Fellowship", "Research grant", "Temporary"]:
        if label.lower() in lowered:
            return label
    return "Unknown"


def infer_boolean_text(text: object, current: object) -> bool:
    if bool(current):
        return True
    cleaned = clean_unknown(text)
    return cleaned is not None


def convert_salary_to_annual_usd(row: pd.Series) -> float | None:
    salary_min = row.get("salary_min")
    salary_max = row.get("salary_max")
    currency = row.get("salary_currency")
    period = row.get("salary_period")
    if pd.isna(salary_min) and pd.isna(salary_max):
        return None
    midpoint = salary_min if pd.isna(salary_max) else (salary_min + salary_max) / 2.0
    annualized = midpoint
    if period == "monthly":
        annualized = midpoint * 12
    elif period == "weekly":
        annualized = midpoint * 52
    elif period == "daily":
        annualized = midpoint * 260
    elif period == "hourly":
        annualized = midpoint * 2080
    if currency not in CURRENCY_TO_USD:
        return None
    return round(annualized * CURRENCY_TO_USD[currency], 2)


def build_missing_fields(row: pd.Series) -> str:
    required = [
        "posting_date",
        "title",
        "institution",
        "city",
        "country",
        "region",
        "full_text",
        "responsibilities_text",
        "qualifications_text",
        "research_area_text",
    ]
    missing = []
    for field in required:
        value = row.get(field)
        if pd.isna(value) or value in {"Unknown", "", None}:
            missing.append(field)
    return ";".join(missing)


def score_confidence(row: pd.Series) -> str:
    missing_count = 0 if not row["missing_fields"] else len(str(row["missing_fields"]).split(";"))
    if missing_count <= 1:
        return "high"
    if missing_count <= 3:
        return "medium"
    return "low"


def build_duplicate_group_ids(df: pd.DataFrame) -> pd.Series:
    # Use dt.strftime for datetime column to safely handle NaT → empty string
    date_str = df["posting_date"].dt.strftime("%Y-%m-%d").fillna("")
    fingerprints = (
        df["title"].fillna("").astype(str).str.lower().str.strip()
        + "|"
        + df["institution"].fillna("").astype(str).str.lower().str.strip()
        + "|"
        + df["city"].fillna("").astype(str).str.lower().str.strip()
        + "|"
        + df["country"].fillna("").astype(str).str.lower().str.strip()
        + "|"
        + date_str
    )
    return fingerprints.map(lambda text: hashlib.md5(str(text).encode("utf-8")).hexdigest()[:12])
