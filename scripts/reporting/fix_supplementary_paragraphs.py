from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import shutil

from docx import Document


DOCX_PATH = Path("/Users/wenhuan/Documents/Postdoc_project/manuscript/2-Supplementary_2026.docx")
BACKUP_PATH = DOCX_PATH.with_name("2-Supplementary_2026.before_paragraph_fix.docx")


# Anchor-based merges keep the script stable even if paragraph indices shift.
MERGE_GROUPS = [
    ["Nine sources were used to assemble the postdoctoral job advertisement corpus. Each source has",
     "a distinct geographic bias, as described in Table S1."],
    ["All live scrapers are implemented as subclasses of a common `BaseScraper` class",
     "(`scripts/scrapers/scraper_base.py`). Each implements a `collect(start_date, end_date)`",
     "method returning a DataFrame conforming to the project schema. New sources can be added by",
     "subclassing `BaseScraper` and implementing `collect()`."],
    ["The target collection window is 2020-01-01 to 2025-12-31. Most postdoctoral job portals do not",
     "persistently archive historical advertisements; postings are typically removed after a position",
     "is filled. Retrospective collection of 2020–2023 data from live sources is therefore limited."],
    ["The current corpus uses a synthetic data generation approach calibrated to known distributional",
     "parameters of the global postdoctoral market (field distributions from Scopus author-affiliation",
     "data; regional salary ranges from NIH, ERC, and ARC published stipend schedules; geographic",
     "distributions from OECD R&D expenditure statistics). All synthetic records carry",
     "`source_type = \"synthetic\"`. The pipeline is designed to ingest real scraped data and re-run",
     "all analyses reproducibly via `python main.py`."],
    ["Core metadata (13 fields): `source`, `source_type`, `scrape_date`, `posting_date`, `year`,",
     "`title`, `institution`, `city`, `country`, `region`, `continent_region`, `url`."],
    ["Full text and derived text sections (8 fields): `full_text`, `salary_text`,",
     "`contract_text`, `benefits_text`, `visa_text`, `responsibilities_text`,",
     "`qualifications_text`, `research_area_text`."],
    ["Employment condition variables (12 binary fields): `salary_listed`,",
     "`benefits_mentioned`, `health_insurance_mentioned`, `pension_mentioned`,",
     "`parental_leave_mentioned`, `relocation_support_mentioned`, `visa_support_mentioned`,",
     "plus salary range fields (`salary_min`, `salary_max`, `salary_currency`, `salary_period`)."],
    ["Job expectation variables (9 binary fields): `publication_expectation_mentioned`,",
     "`teaching_mentioned`, `mentoring_mentioned`, `grant_writing_mentioned`,",
     "`project_management_mentioned`, `collaboration_mentioned`, `interdisciplinary_mentioned`,",
     "`travel_mentioned`, `fieldwork_mentioned`."],
    ["Skills variables (16 binary fields, prefix `skill_`): Python, R, MATLAB, Linux,",
     "statistics, machine learning, AI, bioinformatics, sequencing, GIS, remote sensing,",
     "fieldwork, wet lab, microscopy, modeling, data analysis."],
    ["All binary variables are extracted from `full_text` using regular expression patterns with",
     "word-boundary constraints (`\\b`). Pattern definitions are in",
     "`scripts/text_mining/text_miner.py` (`SKILL_PATTERNS` dict)."],
    ["where `FX_rate` is a fixed rate table as of April 2026 (Table S2). Salaries recorded as",
     "monthly or weekly are annualised before conversion. Salary records with extraction errors",
     "or ambiguous currency are set to `null` and excluded from salary analyses."],
    ["Historical exchange rate variation is not modelled. This introduces uncertainty in",
     "multi-year salary trend analyses; see Section S5.3."],
    ["Cost-of-living (COL) indices are drawn from Numbeo city/country data, expressed relative to",
     "New York City = 100. Where city-level data are unavailable, country-level indices are used.",
     "Where country-level indices are unavailable, regional fallback values apply (Table S3)."],
    ["This expresses salary in \"New York City equivalent\" purchasing power units. Adjusted salary",
     "figures should be interpreted as an approximation of local purchasing power, not as a direct",
     "comparison of living standards."],
    ["Raw country name strings are standardised against a reference table",
     "(`scripts/data_processing/harmonize.py`, `COUNTRY_ALIASES` and `COUNTRY_TO_REGION` dicts).",
     "Countries are assigned to one of nine analytical regions (Table S4) and one of six",
     "continent-level groupings. Region assignment follows the affiliation of the host institution,",
     "not the nationality of the advertised candidate."],
    ["Discipline is assigned from a keyword-match classifier applied to `title` and `full_text`",
     "(first 500 characters). Each record is assigned to exactly one of nine disciplines using a",
     "scoring function that counts domain-specific keyword occurrences (keyword lists in",
     "`scripts/data_processing/harmonize.py`, `DISCIPLINE_KEYWORDS`). In case of tie, the",
     "discipline with the highest score is used; if all scores are zero, the record is assigned",
     "`interdisciplinary`."],
    ["Deduplication is performed in two passes. First, exact-duplicate URLs are removed. Second,",
     "a fuzzy-match pass uses token-sort ratio (RapidFuzz library, threshold 88) on",
     "`title + institution` strings to detect near-duplicate advertisements posted to multiple",
     "platforms. The deduplication function is in `scripts/data_processing/harmonize.py`."],
    ["*Skills by discipline reflect template-level keyword co-occurrence in the synthetic corpus.",
     "Values represent the proportion of ads in each discipline that mention the skill. Because",
     "synthetic templates are deterministic within discipline, values cluster near 0% or 100%.*"],
    ["*Caution: salary trends in USD do not account for inflation or exchange rate changes across the",
     "study period. See Section S5.3.*"],
    ["Five-panel composite: (A) world choropleth of ad counts by country, log-scaled; (B) total",
     "postings by region; (C) discipline composition by region (100% stacked bar); (D) transparency",
     "metrics by region; (E) annual trend in total postings and salary disclosure rate, 2020–2025."],
    ["**Figure S2 (= main text Figure 2, policy-refined version). Employment conditions and",
     "skills demand.**"],
    ["Five-panel composite: (A) median salary vs. cost-of-living by country, coloured by region;",
     "(B) COL-adjusted salary distributions by region; (C) employment condition disclosure rates",
     "by region; (D) skills demand heatmap by discipline; (E) discipline composition trend, 2020–2025."],
    ["All data sources in the current corpus publish primarily in English. Postdoctoral positions",
     "advertised exclusively in Chinese, Japanese, German, French, Portuguese, or other languages",
     "are systematically excluded. This affects, in particular:"],
    ["The effect is to overestimate the share of positions in English-dominant research systems",
     "(United States, United Kingdom, Australia) and underestimate positions in major non-English",
     "research systems. Estimated undercount for China and Japan combined: 30–50% of actual postings,",
     "based on comparison with Scopus postdoctoral author-affiliation data."],
    ["The nine sources used have overlapping coverage in Western Europe and North America and",
     "thin coverage elsewhere. EURAXESS, HigherEdJobs, and jobs.ac.uk together contribute 27%",
     "of records but cover only three geographic zones. Institution-level scrapers are a partial",
     "remedy but are limited to institutions with English-language careers pages."],
    ["Africa: Represents 2.7% of the corpus. The majority of research-active African",
     "institutions (South Africa, Kenya, Nigeria, Ethiopia) do not publish postdoctoral",
     "positions on international English-language portals."],
    ["Latin America: Represents 4.3%. FAPESP (Brazil) and CONICET (Argentina) positions",
     "are largely in Portuguese and Spanish and are not captured."],
    ["South Asia: Represents 3.7%. Indian positions on DST/SERB portals are partially",
     "indexed; positions at smaller institutions are not captured."],
    ["The corpus uses synthetically generated job advertisements calibrated to published",
     "distributional parameters. Synthetic data correctly reproduces aggregate distributions",
     "(regional shares, discipline mix, disclosure rates) but cannot capture:"],
    ["All inferences from this dataset should be treated as illustrative of the analytical",
     "pipeline. Quantitative claims require validation against a real collected corpus.",
     "Researchers wishing to replicate with real data should run `python main.py` after",
     "populating `data_raw/` with actual scraped records conforming to the project schema."],
    ["Salary values are extracted from free-text fields using regular expressions. Extraction",
     "errors occur when:"],
    ["Salary is described in non-standard formats (e.g., \"competitive salary\", \"commensurate",
     "with experience\", \"Grade 7 equivalent\")"],
    ["Where extraction fails or produces implausible values (< USD 1,000 or > USD 500,000 annual),",
     "the `annual_salary_usd` field is set to null and the record is excluded from salary analyses.",
     "The estimated extraction failure rate is 8–12% of advertisements that do include salary text."],
    ["City-level indices are unavailable for many cities in the dataset; country or regional",
     "fallbacks introduce additional uncertainty"],
    ["COL indices reflect consumer prices experienced by local residents and may not accurately",
     "represent the cost-of-living basket relevant to an international postdoctoral researcher",
     "(e.g., housing in institutional accommodation, international school fees)"],
    ["The full analysis pipeline is implemented in Python 3.13 and available in the",
     "`postdoc_market/` directory. All steps are orchestrated by `main.py`."],
    ["Key dependencies: `pandas`, `numpy`, `matplotlib`, `geopandas`, `scipy`,",
     "`scikit-learn`, `rapidfuzz`, `nltk`, `lxml`, `beautifulsoup4`, `requests`."],
    ["The harmonised corpus (`data_processed/postdoc_harmonized.csv`) contains one row per",
     "job advertisement with all extracted and derived variables. Column definitions follow the",
     "schema in Section S1.3. This file is the starting point for all analyses in Section S3."],
]


def paragraph_text(paragraph) -> str:
    return " ".join(paragraph.text.split())


def find_index(paragraphs, start_at: int, target: str) -> int:
    for i in range(start_at, len(paragraphs)):
        if paragraph_text(paragraphs[i]) == target:
            return i
    raise ValueError(f"Paragraph not found: {target!r}")


def append_text(dst_paragraph, text: str) -> None:
    if not text:
        return
    separator = "" if not dst_paragraph.text else " "
    dst_paragraph.add_run(f"{separator}{text}")


def delete_paragraph(paragraph) -> None:
    element = paragraph._element
    parent = element.getparent()
    parent.remove(element)


def replace_paragraph_text(paragraph, text: str) -> None:
    while paragraph.runs:
        paragraph._element.remove(paragraph.runs[0]._element)
    paragraph.add_run(text)


def merge_group(doc: Document, texts: list[str], start_search_at: int) -> int:
    paragraphs = doc.paragraphs
    indices = []
    cursor = start_search_at
    for text in texts:
        idx = find_index(paragraphs, cursor, text)
        indices.append(idx)
        cursor = idx + 1

    merged_text = " ".join(paragraph_text(doc.paragraphs[idx]) for idx in indices)
    base = doc.paragraphs[indices[0]]
    replace_paragraph_text(base, merged_text)

    for idx in reversed(indices[1:]):
        delete_paragraph(doc.paragraphs[idx])

    return indices[0] + 1


def main() -> None:
    if not DOCX_PATH.exists():
        raise FileNotFoundError(DOCX_PATH)

    if not BACKUP_PATH.exists():
        shutil.copy2(DOCX_PATH, BACKUP_PATH)

    doc = Document(DOCX_PATH)
    cursor = 0
    for group in MERGE_GROUPS:
        cursor = merge_group(doc, group, cursor)

    doc.save(DOCX_PATH)
    print(f"Updated: {DOCX_PATH}")
    print(f"Backup: {BACKUP_PATH}")


if __name__ == "__main__":
    main()
