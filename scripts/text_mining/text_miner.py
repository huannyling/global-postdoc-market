"""
Text mining layer for postdoc job ads.
- Keyword frequency
- Bigram extraction
- Skill extraction (binary + snippets)
- Theme scoring
- Regional and temporal comparisons
"""

import re
import logging
import collections
import pandas as pd
import numpy as np
from itertools import islice

logger = logging.getLogger(__name__)

# ── stopwords (minimal, no NLTK download required) ───────────────────────────
STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "in", "to", "for", "with", "on",
    "at", "by", "from", "as", "be", "is", "are", "was", "were", "will",
    "have", "has", "had", "that", "this", "which", "we", "our", "your",
    "their", "its", "it", "not", "but", "if", "all", "can", "may", "also",
    "should", "must", "would", "you", "they", "he", "she", "i", "me",
    "him", "her", "us", "them", "who", "what", "when", "where", "how",
    "any", "no", "do", "did", "does", "than", "more", "most", "very",
    "other", "such", "into", "about", "up", "out", "so", "there", "here",
    "both", "between", "through", "during", "after", "before", "under",
    "over", "while", "then", "been", "being", "each", "some", "these",
    "those", "per", "within", "across", "well", "including", "using",
    "strong", "excellent", "good", "relevant", "related", "including",
    "new", "high", "work", "research", "position", "candidate", "team",
    "university", "institute", "department", "group", "center", "lab",
}

SKILL_PATTERNS = {
    "Python": r"\bPython\b",
    "R": r"\bR\b(?![\w-])",
    "MATLAB": r"\bMATLAB\b",
    "Linux": r"\bLinux\b|\bUnix\b|\bHPC\b",
    "statistics": r"\bstatistic(s|al)?\b",
    "machine learning": r"\bmachine.learning\b|\bML\b(?![\w])",
    "AI": r"\bartificial.intelligence\b|\b(?<!\w)AI(?!\w)\b",
    "bioinformatics": r"\bbioinfomatics?\b|\bbioinformatics\b",
    "sequencing": r"\bsequencing\b|\bNGS\b|\bRNA.?seq\b|\bscRNA\b",
    "GIS": r"\bGIS\b|Geographic Information",
    "remote sensing": r"\bremote.sensing\b|\bsatellite.imag\b",
    "fieldwork": r"\bfieldwork\b|\bfield.work\b|\bfield.site\b|\bfield.campaign\b",
    "wet lab": r"\bwet.lab\b|\bcell.culture\b|\bPCR\b|\bwestern.blot\b",
    "microscopy": r"\bmicroscopy\b|\bconfocal\b|\belectron.microscop\b",
    "modeling": r"\bmodell?ing\b|\bsimulation\b|\bcomputational.model\b",
    "data analysis": r"\bdata.anal\w+\b|\bdata.science\b",
}

THEME_PATTERNS = {
    "life sciences": r"molecular|cell biology|genomic|proteomic|biochem|stem cell|neuroscience|microbiome",
    "health / medicine": r"epidemiology|public.health|clinical|pharmacology|oncology|psychiatry|biomedical|precision.medicine",
    "ecology / environment / climate": r"ecology|climate|biodiversity|conservation|ecosystem|remote.sensing|atmospheric|marine",
    "computer science / AI": r"machine.learning|deep.learning|neural.network|NLP|computer.vision|algorithm|AI",
    "physical sciences": r"quantum|astrophysics|condensed.matter|photonics|nanoscience|materials.sci|particle.physics",
    "engineering": r"biomedical.engineering|mechanical|civil.engineering|aerospace|nanotechnology|structural",
    "social sciences": r"sociology|political.science|anthropology|social.determinants|migration|gender|inequality",
    "economics": r"econometrics|labor.market|macroeconomics|behavioral.economics|income.inequality|development.economics",
    "interdisciplinary": r"interdisciplinary|complexity|sustainability|one.health|digital.humanities",
}

EXPECTATION_PATTERNS = {
    "publication_expectation_mentioned": r"\bpubli(sh|cation)\b",
    "teaching_mentioned": r"\bteach(ing|er)?\b",
    "mentoring_mentioned": r"\bmentor(ing|ship)?\b",
    "grant_writing_mentioned": r"\bgrant.writing\b|funding.appli",
    "project_management_mentioned": r"\bproject.manag\b",
    "collaboration_mentioned": r"\bcollabor\b",
    "interdisciplinary_mentioned": r"\binterdisciplin\b|cross.disciplin",
    "travel_mentioned": r"\btravel\b|conference|workshop",
    "fieldwork_mentioned": r"\bfieldwork\b|field.work",
}


def tokenize(text):
    if not isinstance(text, str):
        return []
    text = re.sub(r"[^a-zA-Z\s-]", " ", text.lower())
    tokens = text.split()
    return [t for t in tokens if len(t) > 2 and t not in STOPWORDS]


def bigrams(tokens):
    return [" ".join(pair) for pair in zip(tokens, tokens[1:])]


def extract_skill_binary(text):
    if not isinstance(text, str):
        return {f"skill_{k.lower().replace(' ', '_')}": False for k in SKILL_PATTERNS}
    result = {}
    for skill, pattern in SKILL_PATTERNS.items():
        result[f"skill_{skill.lower().replace(' ', '_')}"] = bool(re.search(pattern, text))
    return result


def extract_theme_score(text):
    if not isinstance(text, str):
        return {}
    scores = {}
    for theme, pattern in THEME_PATTERNS.items():
        scores[theme] = len(re.findall(pattern, text, re.IGNORECASE))
    return scores


def top_keywords(df, text_col="full_text", n=50, group_col=None, group_val=None):
    """Return top N keywords from text column, optionally filtered by group."""
    subset = df
    if group_col and group_val:
        subset = df[df[group_col] == group_val]
    counter = collections.Counter()
    for text in subset[text_col].dropna():
        counter.update(tokenize(text))
    return counter.most_common(n)


def top_bigrams_df(df, text_col="full_text", n=30, group_col=None, group_val=None):
    """Return top N bigrams."""
    subset = df
    if group_col and group_val:
        subset = df[df[group_col] == group_val]
    counter = collections.Counter()
    for text in subset[text_col].dropna():
        tokens = tokenize(text)
        counter.update(bigrams(tokens))
    return counter.most_common(n)


def skill_prevalence_by_group(df, group_col):
    """Return skill prevalence rates grouped by group_col."""
    skill_cols = [c for c in df.columns if c.startswith("skill_")]
    result = df.groupby(group_col)[skill_cols].mean().reset_index()
    result.columns = [group_col] + [c.replace("skill_", "") for c in skill_cols]
    return result


def theme_prevalence_by_group(df, group_col):
    """Return discipline counts grouped by group_col."""
    g = df.groupby([group_col, "discipline"]).size().reset_index(name="count")
    pivot = g.pivot(index=group_col, columns="discipline", values="count").fillna(0)
    # normalize to row percentages
    pivot_pct = pivot.div(pivot.sum(axis=1), axis=0) * 100
    return pivot_pct.round(1)


def keyword_trend_by_year(df, keywords, text_col="full_text"):
    """Return binary mention rate for each keyword by year."""
    rows = []
    for year in sorted(df["year"].dropna().unique()):
        subset = df[df["year"] == year]
        row = {"year": int(year), "n": len(subset)}
        for kw in keywords:
            pattern = re.compile(re.escape(kw), re.IGNORECASE)
            row[kw] = subset[text_col].dropna().apply(
                lambda t: bool(pattern.search(t))
            ).mean()
        rows.append(row)
    return pd.DataFrame(rows)


def run_text_mining(df, output_dir):
    """Run all text mining routines and save outputs."""
    import os
    os.makedirs(output_dir, exist_ok=True)

    # Always re-extract skill columns from full_text using word-boundary patterns
    logger.info("[text_mining] re-extracting skill indicators from full_text (word-boundary patterns)...")
    extracted = df["full_text"].apply(extract_skill_binary)
    for col in extracted.iloc[0].keys():
        df[col] = extracted.apply(lambda x: x[col])

    # top global keywords
    kw = top_keywords(df, n=50)
    pd.DataFrame(kw, columns=["keyword", "count"]).to_csv(
        f"{output_dir}/top_keywords_global.csv", index=False
    )

    # top bigrams
    bg = top_bigrams_df(df, n=30)
    pd.DataFrame(bg, columns=["bigram", "count"]).to_csv(
        f"{output_dir}/top_bigrams_global.csv", index=False
    )

    # skill prevalence by region
    skill_by_region = skill_prevalence_by_group(df, "region")
    skill_by_region.to_csv(f"{output_dir}/skill_prevalence_by_region.csv", index=False)

    # skill prevalence by discipline
    skill_by_disc = skill_prevalence_by_group(df, "discipline")
    skill_by_disc.to_csv(f"{output_dir}/skill_prevalence_by_discipline.csv", index=False)

    # discipline composition by region
    theme_by_region = theme_prevalence_by_group(df, "region")
    theme_by_region.to_csv(f"{output_dir}/discipline_by_region.csv")

    # keyword trends by year
    trend_kws = ["machine learning", "AI", "bioinformatics", "climate", "interdisciplinary",
                 "remote sensing", "deep learning", "Python", "sustainability"]
    kw_trends = keyword_trend_by_year(df, trend_kws)
    kw_trends.to_csv(f"{output_dir}/keyword_trends_by_year.csv", index=False)

    # expectation rates by region
    exp_cols = list(EXPECTATION_PATTERNS.keys())
    present_exp = [c for c in exp_cols if c in df.columns]
    if present_exp:
        exp_by_region = df.groupby("region")[present_exp].mean().reset_index()
        exp_by_region.to_csv(f"{output_dir}/expectations_by_region.csv", index=False)

    logger.info(f"[text_mining] all outputs saved → {output_dir}")
    return df
