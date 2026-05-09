from __future__ import annotations

from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd
from docx import Document
from docx.shared import Inches


DOCX_PATH = Path("/Users/wenhuan/Documents/Postdoc_project/manuscript/2-Supplementary_final.docx")
DATA_PATH = Path("/Users/wenhuan/Documents/Postdoc_project/data_processed/analysis_geography_clean.csv")
FIG1_PATH = Path("/Users/wenhuan/Documents/Postdoc_project/figures/figure1_real_data.png")
FIG2_PATH = Path("/Users/wenhuan/Documents/Postdoc_project/figures/figure2_real_data.png")


COUNTRY_TO_REGION = {
    "Germany": "Western Europe",
    "France": "Western Europe",
    "United Kingdom": "Western Europe",
    "Netherlands": "Western Europe",
    "Belgium": "Western Europe",
    "Sweden": "Western Europe",
    "Denmark": "Western Europe",
    "Finland": "Western Europe",
    "Norway": "Western Europe",
    "Switzerland": "Western Europe",
    "Austria": "Western Europe",
    "Italy": "Western Europe",
    "Spain": "Western Europe",
    "Portugal": "Western Europe",
    "Ireland": "Western Europe",
    "Luxembourg": "Western Europe",
    "Iceland": "Western Europe",
    "Malta": "Western Europe",
    "Cyprus": "Western Europe",
    "Poland": "Eastern Europe",
    "Czech Republic": "Eastern Europe",
    "Hungary": "Eastern Europe",
    "Slovakia": "Eastern Europe",
    "Romania": "Eastern Europe",
    "Croatia": "Eastern Europe",
    "Bulgaria": "Eastern Europe",
    "Slovenia": "Eastern Europe",
    "Lithuania": "Eastern Europe",
    "Latvia": "Eastern Europe",
    "Estonia": "Eastern Europe",
    "Serbia": "Eastern Europe",
    "Ukraine": "Eastern Europe",
    "Russia": "Eastern Europe",
    "Belarus": "Eastern Europe",
    "United States": "North America",
    "Canada": "North America",
    "China": "East Asia",
    "Japan": "East Asia",
    "South Korea": "East Asia",
    "Taiwan": "East Asia",
    "Hong Kong": "East Asia",
    "Singapore": "East Asia",
    "Mongolia": "East Asia",
    "India": "South/SE Asia",
    "Pakistan": "South/SE Asia",
    "Bangladesh": "South/SE Asia",
    "Thailand": "South/SE Asia",
    "Vietnam": "South/SE Asia",
    "Malaysia": "South/SE Asia",
    "Indonesia": "South/SE Asia",
    "Philippines": "South/SE Asia",
    "Sri Lanka": "South/SE Asia",
    "Australia": "Oceania",
    "New Zealand": "Oceania",
    "Brazil": "Latin America",
    "Argentina": "Latin America",
    "Chile": "Latin America",
    "Colombia": "Latin America",
    "Mexico": "Latin America",
    "Peru": "Latin America",
    "Uruguay": "Latin America",
    "Israel": "Middle East",
    "Turkey": "Middle East",
    "Saudi Arabia": "Middle East",
    "UAE": "Middle East",
    "Qatar": "Middle East",
    "Iran": "Middle East",
    "Jordan": "Middle East",
    "Lebanon": "Middle East",
    "Kuwait": "Middle East",
    "South Africa": "Africa",
    "Nigeria": "Africa",
    "Kenya": "Africa",
    "Egypt": "Africa",
    "Ethiopia": "Africa",
    "Morocco": "Africa",
    "Ghana": "Africa",
    "Rwanda": "Africa",
    "Tunisia": "Africa",
    "Senegal": "Africa",
    "Tanzania": "Africa",
    "Uganda": "Africa",
}

FX_TO_USD = {
    "GBP": 1.27,
    "EUR": 1.09,
    "USD": 1.00,
    "CAD": 0.74,
    "CHF": 1.11,
    "AUD": 0.65,
    "SGD": 0.74,
    "JPY": 0.0067,
    "CNY": 0.14,
    "KRW": 0.00074,
    "SEK": 0.095,
    "DKK": 0.14,
    "NOK": 0.092,
    "NZD": 0.60,
    "BRL": 0.20,
    "MXN": 0.057,
}

COUNTRY_COL = {
    "United States": 95,
    "Canada": 78,
    "United Kingdom": 82,
    "Germany": 68,
    "France": 72,
    "Netherlands": 74,
    "Switzerland": 118,
    "Sweden": 82,
    "Denmark": 95,
    "Belgium": 71,
    "Austria": 70,
    "Finland": 74,
    "Norway": 102,
    "Italy": 65,
    "Spain": 58,
    "Portugal": 50,
    "Ireland": 85,
    "Iceland": 105,
    "Luxembourg": 88,
    "Poland": 42,
    "Czech Republic": 48,
    "Hungary": 44,
    "Croatia": 50,
    "Romania": 40,
    "Estonia": 58,
    "Latvia": 54,
    "Lithuania": 52,
    "Australia": 82,
    "New Zealand": 76,
    "Japan": 72,
    "South Korea": 65,
    "China": 48,
    "Singapore": 88,
    "Hong Kong": 92,
    "Taiwan": 55,
    "India": 28,
    "Thailand": 38,
    "Malaysia": 42,
    "Vietnam": 30,
    "Indonesia": 32,
    "Philippines": 35,
    "Brazil": 42,
    "Argentina": 35,
    "Chile": 52,
    "Colombia": 38,
    "Mexico": 45,
    "Peru": 38,
    "Saudi Arabia": 55,
    "Israel": 85,
    "Turkey": 40,
    "UAE": 78,
    "Qatar": 72,
    "Iran": 30,
    "Jordan": 50,
    "South Africa": 42,
    "Nigeria": 32,
    "Kenya": 38,
    "Egypt": 28,
    "Morocco": 38,
    "Ethiopia": 25,
    "Ghana": 35,
}

COUNTRY_CURRENCY_OVERRIDE = {
    "Canada": "CAD",
    "Australia": "AUD",
    "New Zealand": "NZD",
}

TABLE_S9_ORDER = ["Western Europe", "North America", "East Asia", "Oceania"]


def annual_usd_from_v2(row: pd.Series) -> float:
    salary = row.get("salary_min_v2", np.nan)
    currency = str(row.get("salary_currency_v2", "")).strip() if pd.notna(row.get("salary_currency_v2", np.nan)) else ""
    period = str(row.get("salary_period_v2", "")).strip() if pd.notna(row.get("salary_period_v2", np.nan)) else ""
    if pd.isna(salary) or not currency:
        return np.nan
    if currency == "USD":
        currency = COUNTRY_CURRENCY_OVERRIDE.get(str(row.get("country", "")).strip(), currency)
    rate = FX_TO_USD.get(currency)
    if rate is None:
        return np.nan
    usd = float(salary) * rate
    if period == "monthly":
        usd *= 12
    elif period == "weekly":
        usd *= 52
    elif period == "hourly":
        usd *= 2080
    if not (15_000 <= usd <= 160_000):
        return np.nan
    return usd


def round_100(value: float) -> int:
    return int(round(float(value) / 100.0) * 100)


def fmt_100(value: float) -> str:
    return f"{round_100(value):,}"


def compute_salary_tables() -> tuple[list[list[str]], list[list[str]]]:
    df = pd.read_csv(DATA_PATH, low_memory=False)
    df["sub_region"] = df["country"].map(COUNTRY_TO_REGION)
    df["annual_usd_recalc"] = df.apply(annual_usd_from_v2, axis=1)
    cost_index = pd.to_numeric(df.get("cost_index"), errors="coerce")
    df["col_index_filled"] = cost_index.combine_first(df["country"].map(COUNTRY_COL))
    df["real_usd_recalc"] = df["annual_usd_recalc"] / (df["col_index_filled"] / 100.0)

    resolved = df[
        df["annual_usd_recalc"].notna()
        & df["country"].notna()
        & df["sub_region"].notna()
    ].copy()

    nominal = (
        resolved.groupby("sub_region")["annual_usd_recalc"]
        .agg(["count", "median", lambda s: s.quantile(0.25), lambda s: s.quantile(0.75)])
        .reset_index()
    )
    nominal.columns = ["region", "n", "median", "q1", "q3"]

    real = (
        resolved.groupby("sub_region")["real_usd_recalc"]
        .agg(["median", lambda s: s.quantile(0.25), lambda s: s.quantile(0.75)])
        .reset_index()
    )
    real.columns = ["region", "median_real", "q1_real", "q3_real"]

    merged = nominal.merge(real, on="region", how="left")
    merged = merged[merged["region"].isin(TABLE_S9_ORDER)].copy()
    merged["region"] = pd.Categorical(merged["region"], TABLE_S9_ORDER, ordered=True)
    merged = merged.sort_values("region")

    s9_rows = [["Region", "n", "Median (USD)", "IQR (Q1-Q3, USD)"]]
    s10_rows = [[
        "Region",
        "n",
        "Median nominal salary (USD)",
        "Median COL-adjusted salary (USD, NYC = 100)",
    ]]

    for row in merged.itertuples(index=False):
        s9_rows.append([
            row.region,
            str(int(row.n)),
            fmt_100(row.median),
            f"{fmt_100(row.q1)}-{fmt_100(row.q3)}",
        ])
        s10_rows.append([
            row.region,
            str(int(row.n)),
            fmt_100(row.median),
            fmt_100(row.median_real),
        ])

    return s9_rows, s10_rows


def find_paragraph(doc: Document, prefix: str):
    for paragraph in doc.paragraphs:
        if paragraph.text.strip().startswith(prefix):
            return paragraph
    raise ValueError(f"Paragraph starting with {prefix!r} not found")


def find_first_paragraph(doc: Document, prefixes: Iterable[str]):
    for prefix in prefixes:
        try:
            return find_paragraph(doc, prefix)
        except ValueError:
            continue
    raise ValueError(f"Paragraph starting with one of {list(prefixes)!r} not found")


def replace_paragraph_text(paragraph, text: str) -> None:
    while paragraph.runs:
        paragraph._element.remove(paragraph.runs[0]._element)
    paragraph.add_run(text)


def set_table_text(table, rows: Iterable[Iterable[str]]) -> None:
    rows = list(rows)
    while len(table.rows) < len(rows):
        table.add_row()
    while len(table.rows) > len(rows):
        table._tbl.remove(table.rows[-1]._tr)
    for r_idx, row in enumerate(rows):
        row = list(row)
        if len(table.columns) != len(row):
            raise ValueError("Table column count mismatch")
        for c_idx, value in enumerate(row):
            table.cell(r_idx, c_idx).text = value


def insert_paragraph_after(anchor_paragraph, text: str = ""):
    new_paragraph = anchor_paragraph.insert_paragraph_before(text)
    anchor_paragraph._p.addnext(new_paragraph._p)
    return new_paragraph


def insert_table_after(anchor_paragraph, rows: list[list[str]], style_name: str | None):
    doc = anchor_paragraph._parent
    table = doc.add_table(rows=len(rows), cols=len(rows[0]), width=Inches(6.5))
    if style_name:
        table.style = style_name
    set_table_text(table, rows)
    anchor_paragraph._p.addnext(table._tbl)
    return table


def has_drawing_after(paragraph) -> bool:
    next_element = paragraph._p.getnext()
    if next_element is None:
        return False
    return "drawing" in next_element.xml


def insert_image_after(anchor_paragraph, image_path: Path, width_inches: float = 6.5) -> None:
    if has_drawing_after(anchor_paragraph):
        return
    image_paragraph = insert_paragraph_after(anchor_paragraph, "")
    image_paragraph.alignment = 1
    run = image_paragraph.add_run()
    run.add_picture(str(image_path), width=Inches(width_inches))


def delete_table_by_header(doc: Document, header_row: list[str]) -> None:
    for table in doc.tables:
        header = [table.cell(0, c).text.strip() for c in range(len(table.columns))]
        if header == header_row:
            table._tbl.getparent().remove(table._tbl)
            return


def main() -> None:
    if not DOCX_PATH.exists():
        raise FileNotFoundError(DOCX_PATH)

    s9_rows, s10_rows = compute_salary_tables()

    doc = Document(DOCX_PATH)

    toc_replacements = {
        "[S1. Supplementary Methods](#s1-supplementary-methods)": "S1. Supplementary Methods",
        "[S2. Supplementary Data Description](#s2-supplementary-data-description)": "S2. Supplementary Results",
        "[S3. Supplementary Analyses](#s3-supplementary-analyses)": "S3. Supplementary Analyses",
        "[S4. Supplementary Figures](#s4-supplementary-figures)": "S4. Supplementary Figures",
        "[S5. Supplementary Limitations](#s5-supplementary-limitations)": "S5. Supplementary Limitations",
        "[S6. Reproducibility and Data Availability](#s6-reproducibility-and-data-availability)": "S6. Reproducibility and Data Availability",
    }
    for old, new in toc_replacements.items():
        try:
            replace_paragraph_text(find_paragraph(doc, old), new)
        except ValueError:
            pass

    s9_table = doc.tables[9]
    set_table_text(s9_table, s9_rows)

    replace_paragraph_text(
        find_first_paragraph(
            doc,
            [
                "Figures to be populated from project data file salary_by_country.csv.",
                "Values are rounded to the nearest USD 100.",
            ],
        ),
        "Values are rounded to the nearest USD 100. Eastern Europe yielded one resolved-country salary record (Poland; USD 32,700) and is omitted to avoid overinterpreting a single observation.",
    )

    replace_paragraph_text(
        find_first_paragraph(
            doc,
            [
                "COL-adjusted salary = nominal salary USD",
                "COL-adjusted salary = nominal salary USD ÷",
            ],
        ),
        "COL-adjusted salary = nominal salary USD ÷ (COL index ÷ 100). Values are rounded to the nearest USD 100. Small sample sizes, especially outside Western Europe and North America, limit interpretation.",
    )

    # Remove any prior S10 table inserted by this script, then insert the current one.
    delete_table_by_header(doc, s10_rows[0])
    s10_caption = find_paragraph(doc, "Table S10. Nominal vs.")
    table_style = s9_table.style.name if s9_table.style is not None else None
    insert_table_after(s10_caption, s10_rows, table_style)

    replace_paragraph_text(
        find_first_paragraph(
            doc,
            [
                "File: figures/figure1_real_data.png",
                "Embedded below. Source files: figures/figure1_real_data.png",
            ],
        ),
        "Embedded below. Source files: figures/figure1_real_data.png and figures/figure1_real_data.pdf",
    )
    replace_paragraph_text(
        find_first_paragraph(
            doc,
            [
                "File: figures/figure2_real_data.png",
                "Embedded below. Source files: figures/figure2_real_data.png",
            ],
        ),
        "Embedded below. Source files: figures/figure2_real_data.png and figures/figure2_real_data.pdf",
    )

    insert_image_after(find_paragraph(doc, "Embedded below. Source files: figures/figure1_real_data.png"), FIG1_PATH)
    insert_image_after(find_paragraph(doc, "Embedded below. Source files: figures/figure2_real_data.png"), FIG2_PATH)

    doc.save(DOCX_PATH)
    print(f"Updated {DOCX_PATH}")


if __name__ == "__main__":
    main()
