from __future__ import annotations

import re
from typing import Iterable

import pandas as pd

from scripts.config import TEXT_MINING_COLUMNS


EMPLOYMENT_PATTERNS = {
    "tm_health_insurance_mentioned": [r"health insurance", r"medical insurance", r"health coverage"],
    "tm_pension_mentioned": [r"\bpension\b", r"retirement plan", r"superannuation"],
    "tm_parental_leave_mentioned": [r"parental leave", r"maternity leave", r"paternity leave", r"family leave"],
    "tm_relocation_support_mentioned": [r"relocation support", r"relocation assistance", r"housing assistance"],
    "tm_visa_sponsorship_mentioned": [r"visa sponsorship", r"visa support", r"work authorization", r"residence permit"],
    "tm_benefits_mentioned": [r"\bbenefits\b", r"professional development funding", r"conference travel funds"],
}

EXPECTATION_PATTERNS = {
    "tm_publication_expectation_mentioned": [r"publish", r"publication", r"manuscript", r"high-impact journals"],
    "tm_teaching_mentioned": [r"\bteach", r"teaching", r"curriculum", r"classroom"],
    "tm_mentoring_mentioned": [r"\bmentor", r"supervise junior", r"mentor students", r"supervis(e|ion)"],
    "tm_grant_writing_mentioned": [r"grant writing", r"grant proposal", r"fellowship application", r"funding proposal"],
    "tm_project_management_mentioned": [r"project management", r"manage shared datasets", r"coordinate", r"deliverables"],
    "tm_collaboration_interdisciplinary_mentioned": [r"collaborat", r"interdisciplinary", r"cross-border teams", r"team science"],
    "tm_travel_fieldwork_mentioned": [r"\btravel\b", r"\bfieldwork\b", r"site visits", r"field campaigns"],
}

SKILL_PATTERNS = {
    "tm_skill_python": [r"\bpython\b"],
    "tm_skill_r": [r"\bR\b", r"\bRStudio\b"],
    "tm_skill_matlab": [r"\bmatlab\b"],
    "tm_skill_linux": [r"\blinux\b", r"unix environment"],
    "tm_skill_statistics": [r"statistics", r"statistical analysis", r"biostatistics"],
    "tm_skill_machine_learning": [r"machine learning", r"deep learning"],
    "tm_skill_ai": [r"artificial intelligence", r"\bAI\b"],
    "tm_skill_bioinformatics": [r"bioinformatics", r"computational biology"],
    "tm_skill_sequencing": [r"sequencing", r"rna-seq", r"genomics"],
    "tm_skill_gis": [r"\bgis\b", r"geographic information systems"],
    "tm_skill_remote_sensing": [r"remote sensing", r"satellite imagery"],
    "tm_skill_fieldwork": [r"\bfieldwork\b", r"field sampling", r"field campaigns"],
    "tm_skill_wet_lab": [r"wet lab", r"molecular biology techniques", r"cell culture"],
    "tm_skill_microscopy": [r"microscopy", r"confocal", r"imaging platform"],
    "tm_skill_modeling": [r"\bmodeling\b", r"\bmodelling\b", r"simulation"],
    "tm_skill_data_analysis": [r"data analysis", r"data analytics", r"analyze datasets"],
}

THEME_PATTERNS = {
    "tm_theme_life_sciences": [r"biology", r"genome", r"cell", r"bioinformatics", r"sequencing"],
    "tm_theme_health_medicine": [r"medicine", r"health", r"clinical", r"biomedical", r"public health"],
    "tm_theme_ecology_environment_climate": [r"ecology", r"environment", r"climate", r"marine biodiversity", r"remote sensing"],
    "tm_theme_computer_science_ai": [r"computer science", r"machine learning", r"artificial intelligence", r"algorithm"],
    "tm_theme_physical_sciences": [r"physics", r"chemistry", r"quantum", r"materials"],
    "tm_theme_engineering": [r"engineering", r"systems", r"renewable energy", r"device"],
    "tm_theme_social_sciences": [r"sociology", r"social science", r"inequality", r"migration"],
    "tm_theme_economics": [r"economics", r"labor markets", r"economic"],
    "tm_theme_interdisciplinary": [r"interdisciplinary", r"cross-disciplinary", r"team science"],
}

CONTRACT_TRACK_PATTERNS = {
    "renewable": [r"renewable", r"renewed annually", r"subject to renewal"],
    "permanent_track": [r"permanent track", r"tenure-track", r"pathway to permanence"],
    "fixed_term": [r"fixed-term", r"fixed term", r"temporary", r"fellowship"],
}

WORKLOAD_PATTERNS = {
    "full-time": [r"full-time", r"full time", r"100% FTE"],
    "part-time": [r"part-time", r"part time", r"50% FTE", r"0\.[0-9]+\s*FTE"],
}


def extract_job_features(df: pd.DataFrame) -> pd.DataFrame:
    base_df = df.drop(columns=[column for column in TEXT_MINING_COLUMNS if column in df.columns]).copy()
    feature_rows = [extract_record_features(record) for record in df.to_dict(orient="records")]
    feature_df = pd.DataFrame(feature_rows).reindex(columns=TEXT_MINING_COLUMNS, fill_value=pd.NA)
    return pd.concat([base_df.reset_index(drop=True), feature_df], axis=1)


def extract_record_features(record: dict[str, object]) -> dict[str, object]:
    texts = collect_text_sources(record)
    features: dict[str, object] = {}

    salary = extract_salary_features(record, texts)
    features.update(salary)

    features.update(extract_contract_features(record, texts))

    for feature_name, patterns in EMPLOYMENT_PATTERNS.items():
        value, snippet, confidence = binary_feature(texts, patterns)
        features[feature_name] = value
        features[f"{feature_name}_snippet"] = snippet
        features[f"{feature_name}_confidence"] = confidence

    for feature_name, patterns in EXPECTATION_PATTERNS.items():
        value, snippet, confidence = binary_feature(texts, patterns)
        features[feature_name] = value
        features[f"{feature_name}_snippet"] = snippet
        features[f"{feature_name}_confidence"] = confidence

    for feature_name, patterns in SKILL_PATTERNS.items():
        value, snippet, confidence = binary_feature(texts, patterns)
        features[feature_name] = value
        features[f"{feature_name}_snippet"] = snippet
        features[f"{feature_name}_confidence"] = confidence

    theme_hits: list[str] = []
    theme_snippets: list[str] = []
    theme_confidences: list[float] = []
    for feature_name, patterns in THEME_PATTERNS.items():
        value, snippet, confidence = binary_feature(texts, patterns)
        features[feature_name] = value
        if value == "yes":
            theme_hits.append(feature_name.replace("tm_theme_", ""))
            if snippet:
                theme_snippets.append(snippet)
            if confidence is not None:
                theme_confidences.append(confidence)

    features["tm_research_theme_snippet"] = " || ".join(theme_snippets[:3]) if theme_snippets else pd.NA
    features["tm_research_theme_confidence"] = round(max(theme_confidences), 2) if theme_confidences else 0.0

    return features


def collect_text_sources(record: dict[str, object]) -> list[tuple[str, str]]:
    order = [
        "full_text",
        "salary_text",
        "contract_text",
        "benefits_text",
        "visa_text",
        "responsibilities_text",
        "qualifications_text",
        "research_area_text",
        "title",
        "discipline",
    ]
    texts: list[tuple[str, str]] = []
    for field in order:
        text = normalize_text(record.get(field))
        if text:
            texts.append((field, text))
    return texts


def extract_salary_features(record: dict[str, object], texts: list[tuple[str, str]]) -> dict[str, object]:
    source_salary_text = normalize_text(record.get("salary_text")) or normalize_text(record.get("salary_raw"))
    salary_values = numeric_salary_from_text(source_salary_text)
    currency = first_currency(source_salary_text) or nullable_string(record.get("salary_currency"))
    period = first_salary_period(source_salary_text) or nullable_string(record.get("salary_period"))

    if salary_values is None:
        raw_min = record.get("salary_min")
        raw_max = record.get("salary_max")
        if pd.notna(raw_min):
            salary_values = (float(raw_min), float(raw_max) if pd.notna(raw_max) else float(raw_min))

    salary_listed = "yes" if salary_values is not None or string_yes(record.get("salary_listed")) else "no"
    snippet = source_salary_text or pd.NA
    confidence = 0.95 if source_salary_text else (0.7 if salary_values is not None else 0.0)

    return {
        "tm_salary_listed": salary_listed,
        "tm_salary_listed_snippet": snippet,
        "tm_salary_listed_confidence": confidence,
        "tm_salary_min": salary_values[0] if salary_values else pd.NA,
        "tm_salary_min_snippet": snippet,
        "tm_salary_min_confidence": confidence if salary_values else 0.0,
        "tm_salary_max": salary_values[1] if salary_values else pd.NA,
        "tm_salary_max_snippet": snippet,
        "tm_salary_max_confidence": confidence if salary_values else 0.0,
        "tm_salary_currency": currency or pd.NA,
        "tm_salary_currency_snippet": snippet if currency else pd.NA,
        "tm_salary_currency_confidence": confidence if currency else 0.0,
        "tm_salary_period": period or pd.NA,
        "tm_salary_period_snippet": snippet if period else pd.NA,
        "tm_salary_period_confidence": confidence if period else 0.0,
    }


def extract_contract_features(record: dict[str, object], texts: list[tuple[str, str]]) -> dict[str, object]:
    contract_text = normalize_text(record.get("contract_text"))
    length = numeric_contract_months(contract_text)
    if length is None and pd.notna(record.get("contract_length_months")):
        length = float(record["contract_length_months"])

    track_value, track_snippet, track_confidence = categorical_feature(texts, CONTRACT_TRACK_PATTERNS)
    workload_value, workload_snippet, workload_confidence = categorical_feature(texts, WORKLOAD_PATTERNS)

    return {
        "tm_contract_length_months": length if length is not None else pd.NA,
        "tm_contract_length_snippet": contract_text if length is not None and contract_text else pd.NA,
        "tm_contract_length_confidence": 0.95 if contract_text and length is not None else (0.7 if length is not None else 0.0),
        "tm_contract_track": track_value or pd.NA,
        "tm_contract_track_snippet": track_snippet,
        "tm_contract_track_confidence": track_confidence,
        "tm_workload": workload_value or pd.NA,
        "tm_workload_snippet": workload_snippet,
        "tm_workload_confidence": workload_confidence,
    }


def binary_feature(texts: Iterable[tuple[str, str]], patterns: list[str]) -> tuple[str, object, float]:
    for source, text in texts:
        snippet = match_sentence(text, patterns)
        if snippet:
            confidence = 0.95 if source in {"salary_text", "contract_text", "benefits_text", "visa_text", "responsibilities_text", "qualifications_text", "research_area_text"} else 0.8
            return "yes", snippet, confidence
    return "no", pd.NA, 0.0


def categorical_feature(texts: Iterable[tuple[str, str]], mapping: dict[str, list[str]]) -> tuple[str | None, object, float]:
    for label, patterns in mapping.items():
        for source, text in texts:
            snippet = match_sentence(text, patterns)
            if snippet:
                confidence = 0.95 if source in {"contract_text", "full_text"} else 0.8
                return label, snippet, confidence
    return None, pd.NA, 0.0


def match_sentence(text: str, patterns: list[str]) -> str | None:
    for sentence in split_sentences(text):
        for pattern in patterns:
            if re.search(pattern, sentence, flags=re.IGNORECASE):
                return sentence.strip()
    return None


def split_sentences(text: str) -> list[str]:
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+|\n+", text) if part.strip()]


def numeric_salary_from_text(text: str | None) -> tuple[float, float] | None:
    if not text:
        return None
    values = [float(value.replace(",", "")) for value in re.findall(r"(\d[\d,\.]*)", text)[:2]]
    if not values:
        return None
    if len(values) == 1:
        return values[0], values[0]
    return values[0], values[1]


def first_currency(text: str | None) -> str | None:
    if not text:
        return None
    match = re.search(r"(USD|EUR|GBP|CHF|CAD|AUD)", text, flags=re.IGNORECASE)
    return match.group(1).upper() if match else None


def first_salary_period(text: str | None) -> str | None:
    if not text:
        return None
    lowered = text.lower()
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


def numeric_contract_months(text: str | None) -> float | None:
    if not text:
        return None
    match = re.search(r"(\d+)\s*month", text, flags=re.IGNORECASE)
    return float(match.group(1)) if match else None


def normalize_text(value: object) -> str | None:
    text = str(value).strip()
    if not text or text.lower() == "unknown" or text.lower() == "nan":
        return None
    return text


def nullable_string(value: object) -> str | None:
    text = normalize_text(value)
    return text.upper() if text else None


def string_yes(value: object) -> bool:
    text = str(value).strip().lower()
    return text in {"yes", "true", "1"}
