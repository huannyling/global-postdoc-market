"""
Generate reports/v2_dataset_update_summary.md after the full v2 collection run.

Compares postdoc_jobs_master_real_salary_fixed.csv (v1 baseline) with
postdoc_jobs_master_real_v2.csv (v2 updated), and summarises each
analysis dataset.
"""
from __future__ import annotations

from datetime import date
from pathlib import Path

import pandas as pd

ROOT     = Path(__file__).resolve().parents[1]
PROC_DIR = ROOT / "data_processed"
REP_DIR  = ROOT / "reports"
REP_DIR.mkdir(exist_ok=True)

V1_MASTER = PROC_DIR / "postdoc_jobs_master_real_salary_fixed.csv"
V2_MASTER = PROC_DIR / "postdoc_jobs_master_real_v2.csv"
GEO_CSV   = PROC_DIR / "analysis_geography.csv"
SAL_CSV   = PROC_DIR / "analysis_salary_transparency.csv"
FT_CSV    = PROC_DIR / "analysis_full_text.csv"
TIME_CSV  = PROC_DIR / "analysis_time.csv"

SOURCE_LABELS = {
    "linkedin_jobs":             "LinkedIn",
    "jobs_ac_uk":                "jobs.ac.uk",
    "the_unijobs":               "THE Unijobs",
    "nature_careers_playwright": "Nature Careers",
    "euraxess":                  "EURAXESS",
    "science_careers":           "Science Careers",
    "euro_science_jobs":         "EuroScience Jobs",
}


def _pct(val: float) -> str:
    return f"{val:.1f}%"


def _load(p: Path) -> pd.DataFrame | None:
    if not p.exists():
        return None
    return pd.read_csv(p, low_memory=False)


def _source_table(v1: pd.DataFrame, v2: pd.DataFrame) -> str:
    v1_counts = v1["source"].value_counts()
    v2_counts = v2["source"].value_counts()
    all_srcs  = sorted(set(v1_counts.index) | set(v2_counts.index))
    lines = [
        "| Source | v1 records | v2 records | Delta |",
        "|---|---:|---:|---:|",
    ]
    total_delta = 0
    for src in all_srcs:
        n1    = int(v1_counts.get(src, 0))
        n2    = int(v2_counts.get(src, 0))
        delta = n2 - n1
        total_delta += delta
        label = SOURCE_LABELS.get(src, src)
        marker = f"+{delta}" if delta > 0 else str(delta)
        lines.append(f"| {label} | {n1:,} | {n2:,} | **{marker}** |")
    lines.append(f"| **TOTAL** | **{len(v1):,}** | **{len(v2):,}** | **+{total_delta:,}** |")
    return "\n".join(lines)


def _salary_table(v1: pd.DataFrame, v2: pd.DataFrame) -> str:
    lines = [
        "| Metric | v1 (all records) | v2 (all records) |",
        "|---|---:|---:|",
    ]
    for col, label in [
        ("salary_text_listed_v2",       "Salary text detected (%)"),
        ("salary_numeric_extracted_v2", "Numeric salary extracted (%)"),
        ("salary_min_v2",               "salary_min populated (%)"),
    ]:
        v1_val = 100 * v1[col].mean() if col in v1.columns else float("nan")
        v2_val = 100 * v2[col].mean() if col in v2.columns else float("nan")
        v1_str = _pct(v1_val) if not pd.isna(v1_val) else "N/A"
        v2_str = _pct(v2_val) if not pd.isna(v2_val) else "N/A"
        lines.append(f"| {label} | {v1_str} | {v2_str} |")
    return "\n".join(lines)


def _date_coverage_table(v1: pd.DataFrame, v2: pd.DataFrame) -> str:
    lines = [
        "| Source | v1 date coverage | v2 date coverage |",
        "|---|---:|---:|",
    ]
    all_srcs = sorted(set(v1["source"].unique()) | set(v2["source"].unique()))
    for src in all_srcs:
        g1    = v1[v1["source"] == src]
        g2    = v2[v2["source"] == src]
        pct1  = 100 * pd.to_datetime(g1["posting_date"], errors="coerce").notna().mean() if len(g1) else float("nan")
        pct2  = 100 * pd.to_datetime(g2["posting_date"], errors="coerce").notna().mean() if len(g2) else float("nan")
        s1    = _pct(pct1) if not pd.isna(pct1) else "N/A"
        s2    = _pct(pct2) if not pd.isna(pct2) else "N/A"
        label = SOURCE_LABELS.get(src, src)
        lines.append(f"| {label} | {s1} | {s2} |")
    return "\n".join(lines)


def _full_text_table(v1: pd.DataFrame, v2: pd.DataFrame) -> str:
    def _ft_pct(df: pd.DataFrame) -> float:
        if "full_text" not in df.columns:
            return float("nan")
        return 100 * (
            df["full_text"].notna()
            & ~df["full_text"].astype(str).str.strip().str.lower().isin(["unknown", "nan", "none", ""])
            & (df["full_text"].astype(str).str.len() >= 100)
        ).mean()

    lines = [
        "| Source | v1 full_text coverage | v2 full_text coverage |",
        "|---|---:|---:|",
    ]
    all_srcs = sorted(set(v1["source"].unique()) | set(v2["source"].unique()))
    for src in all_srcs:
        g1   = v1[v1["source"] == src]
        g2   = v2[v2["source"] == src]
        p1   = _ft_pct(g1)
        p2   = _ft_pct(g2)
        s1   = _pct(p1) if not pd.isna(p1) else "N/A"
        s2   = _pct(p2) if not pd.isna(p2) else "N/A"
        label = SOURCE_LABELS.get(src, src)
        lines.append(f"| {label} | {s1} | {s2} |")
    return "\n".join(lines)


def _analysis_datasets_section(geo, sal, ft, tm) -> str:
    parts = []
    if geo is not None:
        parts.append(f"- **analysis_geography.csv**: {len(geo):,} postdoc-equivalent records (all sources incl. LinkedIn)")
    if sal is not None:
        parts.append(f"- **analysis_salary_transparency.csv**: {len(sal):,} records (LinkedIn excluded)")
    if ft is not None:
        parts.append(f"- **analysis_full_text.csv**: {len(ft):,} records with usable full text (≥100 chars)")
    if tm is not None:
        parts.append(f"- **analysis_time.csv**: {len(tm):,} records with valid posting_date")
        if "source" in tm.columns:
            src_breakdown = tm["source"].value_counts()
            for src, n in src_breakdown.items():
                label = SOURCE_LABELS.get(src, src)
                parts.append(f"  - {label}: {n:,}")
    return "\n".join(parts)


def main() -> None:
    print("[report] loading datasets …")
    v1  = _load(V1_MASTER)
    v2  = _load(V2_MASTER)
    geo = _load(GEO_CSV)
    sal = _load(SAL_CSV)
    ft  = _load(FT_CSV)
    tm  = _load(TIME_CSV)

    if v1 is None or v2 is None:
        print("[report] ERROR: master datasets not found")
        return

    # Count new records by source
    v1_counts = v1["source"].value_counts()
    v2_counts = v2["source"].value_counts()
    new_by_source = {
        src: int(v2_counts.get(src, 0) - v1_counts.get(src, 0))
        for src in v2_counts.index
        if v2_counts.get(src, 0) > v1_counts.get(src, 0)
    }
    total_new = sum(new_by_source.values())

    euraxess_new   = new_by_source.get("euraxess", 0)
    unijobs_new    = new_by_source.get("the_unijobs", 0)

    # Salary improvement
    sal_col_num = "salary_numeric_extracted_v2"
    v1_sal_rate = 100 * v1[sal_col_num].mean() if sal_col_num in v1.columns else None
    v2_sal_rate = 100 * v2[sal_col_num].mean() if sal_col_num in v2.columns else None

    # Date coverage improvement for THE Unijobs
    g1_uni  = v1[v1["source"] == "the_unijobs"]
    g2_uni  = v2[v2["source"] == "the_unijobs"]
    uni_dt1 = 100 * pd.to_datetime(g1_uni["posting_date"], errors="coerce").notna().mean() if len(g1_uni) else 0
    uni_dt2 = 100 * pd.to_datetime(g2_uni["posting_date"], errors="coerce").notna().mean() if len(g2_uni) else 0

    today_str = str(date.today())

    md = f"""# v2 Dataset Update Summary

**Generated:** {today_str}
**Pipeline:** EURAXESS v2 (full) + THE Unijobs v2 (full)

---

## 1. New Records Added

**Total new postdoc-equivalent records:** +{total_new:,}

| Source | New records added |
|---|---:|
| EURAXESS (v2) | {euraxess_new:,} |
| THE Unijobs (v2) | {unijobs_new:,} |

### Full source breakdown (v1 → v2)

{_source_table(v1, v2)}

---

## 2. Salary Extraction

{_salary_table(v1, v2)}

### By source (v2)
"""
    if sal is not None and "salary_numeric_extracted_v2" in sal.columns:
        sal_by_src = (
            sal.groupby("source")["salary_numeric_extracted_v2"]
            .mean()
            .multiply(100)
            .rename(index=SOURCE_LABELS)
            .sort_values(ascending=False)
        )
        md += "\n| Source | Numeric salary rate |\n|---|---:|\n"
        for src_lbl, pct in sal_by_src.items():
            md += f"| {src_lbl} | {_pct(pct)} |\n"
    else:
        md += "\n_Salary dataset not available._\n"

    md += f"""
**Key improvement:** EURAXESS v2 scraper now fetches detail pages, providing
salary information from the "Offer Description" section. Previous v1 scraper
collected listing-page metadata only → 0% salary coverage for EURAXESS.

---

## 3. Posting Date Coverage

{_date_coverage_table(v1, v2)}

**Key improvement — THE Unijobs:** `posting_date` coverage increased from
~{uni_dt1:.0f}% (v1) to ~{uni_dt2:.0f}% (v2) by extracting the
`og:article:published_time` meta tag from each detail page.
This enables the time-series analysis panel in Figure 2 (previously invalid).

---

## 4. Full-Text Quality

{_full_text_table(v1, v2)}

**Key improvements (v2):**
- EURAXESS v2: real `full_text` from the "Offer Description" section of each detail page
  (replaced listing-snippet placeholder)
- THE Unijobs v2: real `full_text` from `.mds-grid-col-lg-8` + "Job Details" section
  (replaced listing-snippet placeholder)

---

## 5. Analysis Datasets

{_analysis_datasets_section(geo, sal, ft, tm)}

---

## 6. Figures

| Figure | Output |
|---|---|
| Figure 1 v2 | `figures/figure1_v2.png` / `.pdf` |
| Figure 2 v2 | `figures/figure2_v2.png` / `.pdf` |

**Figure 1 panels:** global world map · region counts · salary transparency (corrected) · source composition
**Figure 2 panels:** top countries · **time distribution (new)** · salary by source · data completeness · institution concentration

---

## 7. Remaining Limitations

- **LinkedIn** (largest source, {int(v2_counts.get("linkedin_jobs", 0)):,} records): geography and visibility analysis only.
  No salary disclosure, no full-text access. Excluded from salary and full-text analyses.
- **Workday** (16 North American universities): skipped — platform was in scheduled maintenance.
  Retry after 24–48 h. Expected: 50–200 additional postdoc records.
- **China sources**: require mainland China IP; 0 records collected from outside China. Skipped.
- **Indeed CA**: excluded — Cloudflare blocks all headless access; ToS risk.
- **Theme tags** (tm_theme_* columns): populated only for sources with usable full_text;
  LinkedIn and records without full_text have 0% theme coverage.
- **Salary numeric extraction**: limited by text variability; "competitive salary" and
  text-only salary descriptions are flagged but not quantified.

---

*Report generated automatically by `scripts/generate_v2_report.py`.*
"""

    out = REP_DIR / "v2_dataset_update_summary.md"
    out.write_text(md, encoding="utf-8")
    print(f"[report] saved → {out}")


if __name__ == "__main__":
    main()
