"""
Deep analysis of the postdoctoral job market.

Topics:
1. Global geography
2. Regional discipline composition
3. Salary transparency
4. Contract/benefits transparency
5. Visa/relocation support
6. Skills demand
7. Research theme variation
8. 2020–2025 trends
9. Salary vs cost-of-living
10. Policy-relevant information asymmetry
"""

import os
import logging
import pandas as pd
import numpy as np
from scipy import stats

logger = logging.getLogger(__name__)


def geography_summary(df):
    """Country-level ad counts and share."""
    total = len(df)
    g = df.groupby(["country", "region", "continent_region"]).agg(
        n_ads=("title", "count"),
        pct_salary=("salary_listed", "mean"),
        median_salary=("annual_salary_usd", "median"),
    ).reset_index()
    g["share_pct"] = (g["n_ads"] / total * 100).round(2)
    g["pct_salary"] = (g["pct_salary"] * 100).round(1)
    g["median_salary"] = g["median_salary"].round(-2)
    return g.sort_values("n_ads", ascending=False).reset_index(drop=True)


def regional_salary_analysis(df):
    """Salary statistics by region."""
    g = df.groupby("region").agg(
        n=("annual_salary_usd", "count"),
        mean_salary=("annual_salary_usd", "mean"),
        median_salary=("annual_salary_usd", "median"),
        p25_salary=("annual_salary_usd", lambda x: x.quantile(0.25)),
        p75_salary=("annual_salary_usd", lambda x: x.quantile(0.75)),
        pct_listed=("salary_listed", "mean"),
        mean_adj_salary=("adjusted_salary_usd", "mean"),
        median_adj_salary=("adjusted_salary_usd", "median"),
        mean_col=("cost_of_living_index", "mean"),
    ).reset_index()
    for col in ["mean_salary", "median_salary", "p25_salary", "p75_salary",
                "mean_adj_salary", "median_adj_salary"]:
        g[col] = g[col].round(-2)
    g["pct_listed"] = (g["pct_listed"] * 100).round(1)
    g["mean_col"] = g["mean_col"].round(1)
    return g.sort_values("median_salary", ascending=False).reset_index(drop=True)


def transparency_analysis(df):
    """Information transparency metrics by region."""
    metrics = {
        "salary_listed": "Salary listed",
        "contract_length_months": "Contract length stated",
        "benefits_mentioned": "Benefits mentioned",
        "visa_support_mentioned": "Visa support mentioned",
        "relocation_support_mentioned": "Relocation support mentioned",
        "health_insurance_mentioned": "Health insurance mentioned",
        "parental_leave_mentioned": "Parental leave mentioned",
    }
    rows = []
    for region in sorted(df["region"].dropna().unique()):
        sub = df[df["region"] == region]
        row = {"region": region, "n": len(sub)}
        for col, label in metrics.items():
            if col == "contract_length_months":
                row[label] = (sub[col].notna()).mean() * 100
            elif col in df.columns:
                row[label] = sub[col].mean() * 100 if sub[col].dtype == bool or sub[col].isin([0, 1, True, False]).all() else sub[col].notna().mean() * 100
            else:
                row[label] = None
        rows.append(row)
    return pd.DataFrame(rows).round(1)


def visa_support_by_region(df):
    """Visa and relocation support rates by region."""
    cols = ["visa_support_mentioned", "relocation_support_mentioned",
            "benefits_mentioned", "health_insurance_mentioned",
            "pension_mentioned", "parental_leave_mentioned"]
    present = [c for c in cols if c in df.columns]
    g = df.groupby("region")[present].mean().reset_index()
    for c in present:
        g[c] = (g[c] * 100).round(1)
    return g


def skills_by_region(df):
    """Skill mention rates by region."""
    skill_cols = [c for c in df.columns if c.startswith("skill_")]
    g = df.groupby("region")[skill_cols].mean().reset_index()
    g.columns = ["region"] + [c.replace("skill_", "") for c in skill_cols]
    for c in g.columns[1:]:
        g[c] = (g[c] * 100).round(1)
    return g


def skills_by_discipline(df):
    """Skill mention rates by discipline."""
    skill_cols = [c for c in df.columns if c.startswith("skill_")]
    g = df.groupby("discipline")[skill_cols].mean().reset_index()
    g.columns = ["discipline"] + [c.replace("skill_", "") for c in skill_cols]
    for c in g.columns[1:]:
        g[c] = (g[c] * 100).round(1)
    return g


def trends_by_year(df):
    """Annual trend analysis 2020–2025."""
    g = df.groupby("year").agg(
        n_ads=("title", "count"),
        pct_salary_listed=("salary_listed", "mean"),
        median_salary_usd=("annual_salary_usd", "median"),
        pct_visa=("visa_support_mentioned", "mean"),
        pct_benefits=("benefits_mentioned", "mean"),
        pct_ml=("skill_machine_learning", "mean"),
        pct_ai=("skill_ai", "mean"),
        pct_python=("skill_python", "mean"),
        pct_r=("skill_r", "mean"),
        n_countries=("country", "nunique"),
        n_regions=("region", "nunique"),
    ).reset_index()
    for col in ["pct_salary_listed", "pct_visa", "pct_benefits", "pct_ml", "pct_ai", "pct_python", "pct_r"]:
        g[col] = (g[col] * 100).round(1)
    g["median_salary_usd"] = g["median_salary_usd"].round(-2)
    return g[g["year"].between(2020, 2025)].reset_index(drop=True)


def salary_vs_col_by_country(df):
    """Country-level salary vs cost-of-living data for scatter."""
    g = df.groupby(["country", "region"]).agg(
        n=("annual_salary_usd", "count"),
        median_salary_usd=("annual_salary_usd", "median"),
        mean_col=("cost_of_living_index", "mean"),
        median_adj_salary=("adjusted_salary_usd", "median"),
        pct_listed=("salary_listed", "mean"),
    ).reset_index()
    g = g[g["n"] >= 5].copy()
    g["median_salary_usd"] = g["median_salary_usd"].round(-2)
    g["median_adj_salary"] = g["median_adj_salary"].round(-2)
    g["pct_listed"] = (g["pct_listed"] * 100).round(1)
    return g.sort_values("median_salary_usd", ascending=False).reset_index(drop=True)


def information_asymmetry(df):
    """Policy-relevant asymmetry analysis."""
    regions = sorted(df["region"].dropna().unique())
    rows = []
    for region in regions:
        sub = df[df["region"] == region]
        row = {
            "region": region,
            "n": len(sub),
            "pct_no_salary": (1 - sub["salary_listed"].mean()) * 100,
            "pct_no_contract_length": (sub["contract_length_months"].isna()).mean() * 100,
            "pct_no_benefits": (1 - sub.get("benefits_mentioned", pd.Series(False)).mean()) * 100,
            "pct_no_visa_info": (1 - sub.get("visa_support_mentioned", pd.Series(False)).mean()) * 100,
        }
        rows.append(row)
    result = pd.DataFrame(rows).round(1)
    return result


def discipline_by_region(df):
    """Cross-tab of disciplines by region (100% stacked)."""
    g = df.groupby(["region", "discipline"]).size().reset_index(name="count")
    pivot = g.pivot(index="region", columns="discipline", values="count").fillna(0)
    pivot_pct = pivot.div(pivot.sum(axis=1), axis=0) * 100
    return pivot_pct.round(1)


def contract_analysis(df):
    """Contract length and type analysis."""
    g = df.groupby("region").agg(
        mean_months=("contract_length_months", "mean"),
        median_months=("contract_length_months", "median"),
        pct_full_time=("full_time_part_time", lambda x: (x == "full-time").mean() * 100),
    ).reset_index()
    g["mean_months"] = g["mean_months"].round(1)
    g["median_months"] = g["median_months"].round(1)
    g["pct_full_time"] = g["pct_full_time"].round(1)

    # contract type breakdown
    ct = df.groupby(["region", "contract_type"]).size().reset_index(name="count")
    ct_pivot = ct.pivot(index="region", columns="contract_type", values="count").fillna(0)
    ct_pivot_pct = ct_pivot.div(ct_pivot.sum(axis=1), axis=0) * 100

    return g, ct_pivot_pct.round(1)


def run_analysis(df, output_dir):
    """Run all analyses and save CSVs."""
    os.makedirs(output_dir, exist_ok=True)

    geo = geography_summary(df)
    geo.to_csv(f"{output_dir}/geography_summary.csv", index=False)

    sal = regional_salary_analysis(df)
    sal.to_csv(f"{output_dir}/salary_by_region.csv", index=False)

    trans = transparency_analysis(df)
    trans.to_csv(f"{output_dir}/transparency_by_region.csv", index=False)

    visa = visa_support_by_region(df)
    visa.to_csv(f"{output_dir}/visa_support_by_region.csv", index=False)

    sk_reg = skills_by_region(df)
    sk_reg.to_csv(f"{output_dir}/skills_by_region.csv", index=False)

    sk_disc = skills_by_discipline(df)
    sk_disc.to_csv(f"{output_dir}/skills_by_discipline.csv", index=False)

    trends = trends_by_year(df)
    trends.to_csv(f"{output_dir}/trends_by_year.csv", index=False)

    sal_col = salary_vs_col_by_country(df)
    sal_col.to_csv(f"{output_dir}/salary_vs_col_by_country.csv", index=False)

    asym = information_asymmetry(df)
    asym.to_csv(f"{output_dir}/information_asymmetry.csv", index=False)

    disc_reg = discipline_by_region(df)
    disc_reg.to_csv(f"{output_dir}/discipline_by_region.csv")

    contract_g, ct_pct = contract_analysis(df)
    contract_g.to_csv(f"{output_dir}/contract_analysis.csv", index=False)
    ct_pct.to_csv(f"{output_dir}/contract_type_by_region.csv")

    logger.info(f"[analysis] all outputs saved → {output_dir}")

    return {
        "geography": geo,
        "salary": sal,
        "transparency": trans,
        "visa": visa,
        "skills_region": sk_reg,
        "skills_discipline": sk_disc,
        "trends": trends,
        "salary_col": sal_col,
        "asymmetry": asym,
        "discipline_region": disc_reg,
        "contract": contract_g,
    }
