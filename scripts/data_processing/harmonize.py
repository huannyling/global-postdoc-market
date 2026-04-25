"""
Data harmonization pipeline:
- Deduplication
- Country / region / continent standardization
- Institution name normalization
- Salary conversion to annual USD
- Cost-of-living enrichment
- Discipline assignment
"""

import re
import logging
import pandas as pd
import numpy as np
from rapidfuzz import fuzz, process

logger = logging.getLogger(__name__)

# ── geography tables ──────────────────────────────────────────────────────────

COUNTRY_ALIASES = {
    "UK": "United Kingdom", "U.K.": "United Kingdom", "Great Britain": "United Kingdom",
    "USA": "United States", "U.S.A.": "United States", "U.S.": "United States",
    "US": "United States", "United States of America": "United States",
    "PRC": "China", "P.R. China": "China", "China (PRC)": "China",
    "Korea": "South Korea", "Republic of Korea": "South Korea",
    "Czechia": "Czech Republic",
    "Emirates": "UAE", "United Arab Emirates": "UAE",
    "Taiwan (ROC)": "Taiwan",
    "Iran (Islamic Republic)": "Iran",
    "Viet Nam": "Vietnam",
    "The Netherlands": "Netherlands",
}

COUNTRY_TO_REGION = {
    # Western Europe
    "Germany": "Western Europe", "France": "Western Europe", "United Kingdom": "Western Europe",
    "Netherlands": "Western Europe", "Belgium": "Western Europe", "Sweden": "Western Europe",
    "Denmark": "Western Europe", "Finland": "Western Europe", "Norway": "Western Europe",
    "Switzerland": "Western Europe", "Austria": "Western Europe", "Italy": "Western Europe",
    "Spain": "Western Europe", "Portugal": "Western Europe", "Ireland": "Western Europe",
    "Luxembourg": "Western Europe", "Iceland": "Western Europe", "Malta": "Western Europe",
    "Cyprus": "Western Europe",
    # Eastern Europe
    "Poland": "Eastern Europe", "Czech Republic": "Eastern Europe", "Hungary": "Eastern Europe",
    "Slovakia": "Eastern Europe", "Romania": "Eastern Europe", "Croatia": "Eastern Europe",
    "Bulgaria": "Eastern Europe", "Slovenia": "Eastern Europe", "Lithuania": "Eastern Europe",
    "Latvia": "Eastern Europe", "Estonia": "Eastern Europe", "Serbia": "Eastern Europe",
    "Ukraine": "Eastern Europe", "Belarus": "Eastern Europe", "Russia": "Eastern Europe",
    # North America
    "United States": "North America", "Canada": "North America", "Mexico": "Latin America",
    # East Asia
    "China": "East Asia", "Japan": "East Asia", "South Korea": "East Asia",
    "Taiwan": "East Asia", "Hong Kong": "East Asia", "Singapore": "East Asia",
    "Mongolia": "East Asia",
    # South Asia
    "India": "South Asia", "Pakistan": "South Asia", "Bangladesh": "South Asia",
    "Sri Lanka": "South Asia", "Nepal": "South Asia",
    # Southeast Asia
    "Thailand": "East Asia", "Vietnam": "East Asia", "Malaysia": "East Asia",
    "Indonesia": "East Asia", "Philippines": "East Asia",
    # Oceania
    "Australia": "Oceania", "New Zealand": "Oceania", "Papua New Guinea": "Oceania",
    # Latin America
    "Brazil": "Latin America", "Argentina": "Latin America", "Chile": "Latin America",
    "Colombia": "Latin America", "Peru": "Latin America", "Venezuela": "Latin America",
    "Ecuador": "Latin America", "Bolivia": "Latin America", "Uruguay": "Latin America",
    "Paraguay": "Latin America", "Cuba": "Latin America",
    # Middle East
    "Saudi Arabia": "Middle East", "Israel": "Middle East", "Turkey": "Middle East",
    "UAE": "Middle East", "Qatar": "Middle East", "Iran": "Middle East",
    "Iraq": "Middle East", "Jordan": "Middle East", "Lebanon": "Middle East",
    "Kuwait": "Middle East", "Bahrain": "Middle East", "Oman": "Middle East",
    # Africa
    "South Africa": "Africa", "Nigeria": "Africa", "Kenya": "Africa",
    "Egypt": "Africa", "Ethiopia": "Africa", "Ghana": "Africa",
    "Tanzania": "Africa", "Uganda": "Africa", "Rwanda": "Africa",
    "Morocco": "Africa", "Tunisia": "Africa", "Cameroon": "Africa",
    "Senegal": "Africa",
}

REGION_TO_CONTINENT = {
    "Western Europe": "Europe",
    "Eastern Europe": "Europe",
    "North America": "North America",
    "East Asia": "Asia",
    "South Asia": "Asia",
    "Middle East": "Asia/Middle East",
    "Oceania": "Oceania",
    "Latin America": "Latin America",
    "Africa": "Africa",
}

COST_OF_LIVING = {
    "United States": 95, "Canada": 78, "United Kingdom": 82, "Germany": 68, "France": 72,
    "Netherlands": 74, "Switzerland": 118, "Sweden": 82, "Denmark": 95, "Belgium": 71,
    "Austria": 70, "Finland": 74, "Norway": 102, "Italy": 65, "Spain": 58, "Portugal": 50,
    "Ireland": 85, "Iceland": 105,
    "Australia": 82, "New Zealand": 76, "Japan": 72, "South Korea": 65, "China": 48,
    "Singapore": 88, "Hong Kong": 92, "Taiwan": 55, "Israel": 85, "UAE": 78,
    "Saudi Arabia": 58, "Turkey": 35, "Qatar": 72, "Iran": 20, "Jordan": 40,
    "Brazil": 38, "Mexico": 40, "Argentina": 30, "Chile": 45, "Colombia": 35,
    "Peru": 32, "Uruguay": 42,
    "South Africa": 35, "Nigeria": 28, "Kenya": 30, "Egypt": 22, "Ethiopia": 18,
    "Ghana": 30, "Morocco": 30,
    "India": 25, "Pakistan": 20, "Bangladesh": 18, "Sri Lanka": 25,
    "Poland": 48, "Czech Republic": 52, "Hungary": 42, "Russia": 35,
    "Romania": 38, "Slovakia": 46, "Croatia": 42, "Bulgaria": 32,
    "Lithuania": 45, "Latvia": 42, "Estonia": 52,
    "Sweden": 82, "Norway": 102, "Denmark": 95, "Finland": 74,
    "Vietnam": 30, "Thailand": 32, "Malaysia": 38, "Indonesia": 28, "Philippines": 28,
}

REGION_COL_FALLBACK = {
    "Western Europe": 72, "Eastern Europe": 42, "North America": 88,
    "East Asia": 60, "South Asia": 25, "Oceania": 80,
    "Latin America": 38, "Middle East": 58, "Africa": 28,
}

FX_TO_USD = {
    "USD": 1.00, "EUR": 1.08, "GBP": 1.27, "AUD": 0.65, "CAD": 0.74,
    "CHF": 1.13, "JPY": 0.0067, "CNY": 0.14, "KRW": 0.00075,
    "SEK": 0.096, "DKK": 0.145, "NOK": 0.094, "NZD": 0.60,
    "SGD": 0.74, "HKD": 0.128, "INR": 0.012, "BRL": 0.20,
    "MXN": 0.058, "ZAR": 0.055, "ILS": 0.27, "TRY": 0.031,
    "SAR": 0.267, "AED": 0.272, "QAR": 0.275,
    "PLN": 0.25, "CZK": 0.044, "HUF": 0.0028, "RON": 0.22,
    "SEK": 0.096,
}

CONTRACT_LENGTH_PATTERNS = [
    (r"(\d+)\s*year", lambda m: int(m.group(1)) * 12),
    (r"(\d+)\s*month", lambda m: int(m.group(1))),
    (r"one year", lambda m: 12),
    (r"two year", lambda m: 24),
    (r"three year", lambda m: 36),
]

DISCIPLINE_KEYWORDS = {
    "life sciences": ["molecular biology", "biochemistry", "cell biology", "genetics", "genomics",
                      "proteomics", "stem cell", "neuroscience", "microbiology", "physiology",
                      "immunology", "cancer", "epigenetics", "transcriptomics", "structural biology"],
    "health / medicine": ["epidemiology", "public health", "clinical", "medicine", "pharmacology",
                          "cardiology", "oncology", "psychiatry", "biomedical", "translational",
                          "health", "biostatistics", "medical"],
    "ecology / environment / climate": ["ecology", "environment", "climate", "biodiversity", "conservation",
                                        "marine", "forest", "ecosystem", "atmospheric", "species",
                                        "remote sensing", "GIS", "land use", "carbon", "ocean"],
    "computer science / AI": ["machine learning", "artificial intelligence", "deep learning", "neural network",
                               "computer vision", "natural language processing", "NLP", "robotics",
                               "cybersecurity", "algorithm", "data science", "computational"],
    "physical sciences": ["physics", "chemistry", "astrophysics", "materials", "quantum", "photonics",
                          "condensed matter", "particle physics", "spectroscopy", "nanoscience",
                          "geophysics", "astronomy"],
    "engineering": ["engineering", "biomedical engineering", "civil engineering", "mechanical",
                    "electrical engineering", "chemical engineering", "aerospace", "nanotechnology",
                    "structural", "manufacturing"],
    "social sciences": ["sociology", "political science", "anthropology", "psychology",
                        "communication", "education", "urban studies", "gender", "migration"],
    "economics": ["economics", "econometrics", "finance", "labor market", "macroeconomics",
                  "microeconomics", "development economics", "behavioral economics"],
    "interdisciplinary": ["interdisciplinary", "complexity", "systems biology", "sustainability",
                          "One Health", "digital humanities", "planetary health"],
}


def standardize_country(country_raw):
    if not isinstance(country_raw, str):
        return None
    c = country_raw.strip()
    if c in COUNTRY_ALIASES:
        return COUNTRY_ALIASES[c]
    if c in COUNTRY_TO_REGION:
        return c
    return c


def assign_region(country):
    return COUNTRY_TO_REGION.get(country, None)


def assign_continent(region):
    return REGION_TO_CONTINENT.get(region, None)


def assign_discipline(row):
    """Assign discipline from title and full_text."""
    if pd.notna(row.get("discipline")) and row.get("discipline"):
        return row["discipline"]
    text = " ".join(filter(None, [
        str(row.get("title", "")),
        str(row.get("full_text", ""))[:500],
    ])).lower()
    scores = {}
    for disc, keywords in DISCIPLINE_KEYWORDS.items():
        scores[disc] = sum(1 for kw in keywords if kw.lower() in text)
    best = max(scores, key=scores.get)
    if scores[best] == 0:
        return "interdisciplinary"
    return best


def extract_contract_months(text):
    if not isinstance(text, str):
        return None
    for pattern, func in CONTRACT_LENGTH_PATTERNS:
        m = re.search(pattern, text, re.IGNORECASE)
        if m:
            return func(m)
    return None


def convert_salary_to_usd(row):
    """Convert salary_min/max to annual USD using FX rates."""
    # if already annual_salary_usd is set, keep it
    if pd.notna(row.get("annual_salary_usd")) and row.get("annual_salary_usd"):
        return row["annual_salary_usd"]

    sal_min = row.get("salary_min")
    sal_max = row.get("salary_max")
    currency = row.get("salary_currency", "USD")

    if pd.isna(sal_min) or sal_min is None:
        return None

    mid = (sal_min + (sal_max or sal_min)) / 2
    period = row.get("salary_period", "annual")

    # convert to annual
    if period == "monthly":
        mid *= 12
    elif period == "weekly":
        mid *= 52

    rate = FX_TO_USD.get(str(currency).upper(), 1.0)
    return round(mid * rate, -2)


def enrich_col(row):
    """Add cost-of-living index and adjusted salary."""
    country = row.get("country")
    region = row.get("region")
    col_idx = COST_OF_LIVING.get(country, REGION_COL_FALLBACK.get(region, 50))
    adj_salary = None
    sal = row.get("annual_salary_usd")
    if sal and col_idx:
        adj_salary = round(float(sal) / (col_idx / 100), -2)
    return col_idx, adj_salary


def deduplicate(df, url_col="url", title_col="title", inst_col="institution"):
    """Remove duplicate job ads using URL and fuzzy title+institution matching."""
    before = len(df)
    df = df.drop_duplicates(subset=[url_col]).copy()

    # fuzzy dedup on title+institution
    df["_key"] = (
        df[title_col].fillna("").str.lower().str.strip() + " | " +
        df[inst_col].fillna("").str.lower().str.strip()
    )
    seen = []
    keep = []
    for idx, key in zip(df.index, df["_key"]):
        if not seen:
            seen.append(key)
            keep.append(idx)
            continue
        # compare to last N seen
        recent = seen[-200:]
        best_score = max((fuzz.token_sort_ratio(key, s) for s in recent), default=0)
        if best_score < 88:
            seen.append(key)
            keep.append(idx)

    df = df.loc[keep].drop(columns=["_key"])
    after = len(df)
    logger.info(f"[deduplicate] {before} → {after} rows ({before - after} removed)")
    return df.reset_index(drop=True)


def harmonize(df):
    """Main harmonization function. Returns cleaned DataFrame."""
    logger.info(f"[harmonize] starting with {len(df)} rows")

    # country
    df["country"] = df["country"].apply(standardize_country)

    # region
    mask_no_region = df["region"].isna() | (df["region"] == "")
    df.loc[mask_no_region, "region"] = df.loc[mask_no_region, "country"].apply(assign_region)

    # continent
    df["continent_region"] = df["region"].apply(assign_continent)

    # discipline
    df["discipline"] = df.apply(assign_discipline, axis=1)

    # contract months from text — cast to float to avoid Arrow dtype conflict
    df["contract_length_months"] = pd.to_numeric(df["contract_length_months"], errors="coerce")
    mask_no_contract = df["contract_length_months"].isna()
    if mask_no_contract.any():
        from_contract = df.loc[mask_no_contract, "contract_text"].apply(extract_contract_months)
        df.loc[mask_no_contract, "contract_length_months"] = pd.to_numeric(from_contract, errors="coerce")
    mask_no_contract = df["contract_length_months"].isna()
    if mask_no_contract.any():
        from_text = df.loc[mask_no_contract, "full_text"].apply(extract_contract_months)
        df.loc[mask_no_contract, "contract_length_months"] = pd.to_numeric(from_text, errors="coerce")

    # salary USD
    df["annual_salary_usd"] = df.apply(convert_salary_to_usd, axis=1)

    # COL enrichment
    col_values = df.apply(enrich_col, axis=1)
    df["cost_of_living_index"] = [v[0] for v in col_values]
    df["adjusted_salary_usd"] = [v[1] for v in col_values]

    # year from posting_date
    mask_no_year = df["year"].isna()
    df.loc[mask_no_year, "year"] = pd.to_datetime(
        df.loc[mask_no_year, "posting_date"], errors="coerce"
    ).dt.year

    # salary_listed as bool
    df["salary_listed"] = df["salary_listed"].fillna(False).astype(bool)

    logger.info(f"[harmonize] done: {len(df)} rows")
    return df


def run_harmonize(input_path, output_path):
    df = pd.read_csv(input_path, low_memory=False)
    df = harmonize(df)
    df = deduplicate(df)
    df.to_csv(output_path, index=False)
    logger.info(f"[run_harmonize] saved → {output_path}")
    return df
