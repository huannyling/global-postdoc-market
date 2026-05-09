from __future__ import annotations

import re
from collections import Counter
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


sns.set_theme(style="whitegrid", context="paper")

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "for", "from", "in", "into", "is", "it",
    "of", "on", "or", "our", "the", "to", "with", "will", "this", "that", "their", "your", "we",
    "within", "across", "should", "bring", "required", "preferred", "candidates", "candidate",
    "applicants", "applicant", "project", "research", "postdoctoral", "fellow", "researcher",
    "scientist", "associate", "position", "experience", "relevant", "discipline", "team", "work",
    "working", "strong", "skills", "support", "including", "available", "institution", "university",
    "interdisciplinary", "collaboration", "connected", "focuses", "ability", "international",
    "teaching", "mentoring", "experimental", "months", "salary", "per", "required", "methods",
    "include", "comfortable", "applicants", "graduate", "students", "quantitative", "independent",
    "analyses", "cross", "border", "teams", "prepare", "manuscripts", "high", "impact", "journals",
    "contribute", "reporting", "dissemination", "coordinate", "protocols", "manage", "shared",
    "datasets", "meetings", "excellent", "writing", "inclusive", "science",
}

THEME_GROUPS = {
    "AI / machine learning": [
        "ai", "artificial intelligence", "machine learning", "deep learning", "computer vision",
        "neural networks", "algorithm", "python", "data science",
    ],
    "genomics / bioinformatics": [
        "genomics", "genome", "bioinformatics", "sequencing", "rna-seq", "transcriptomics",
        "computational biology", "single-cell",
    ],
    "ecology / climate / environment": [
        "ecology", "climate", "environment", "environmental", "biodiversity", "remote sensing",
        "marine", "conservation", "fieldwork",
    ],
    "health / biomedical": [
        "health", "biomedical", "medicine", "clinical", "public health", "disease", "imaging",
        "pandemic", "biostatistics",
    ],
    "materials / chemistry / physics": [
        "materials", "chemistry", "physics", "quantum", "spectroscopy", "microscopy",
        "synthesis", "molecular",
    ],
    "engineering": [
        "engineering", "systems", "device", "renewable energy", "mechanical", "electrical",
        "simulation", "modeling",
    ],
    "economics / social sciences": [
        "economics", "economic", "labor markets", "migration", "sociology", "inequality",
        "policy", "social science",
    ],
}

SKILL_COLUMNS = {
    "Python": "tm_skill_python",
    "R": "tm_skill_r",
    "MATLAB": "tm_skill_matlab",
    "Linux": "tm_skill_linux",
    "Statistics": "tm_skill_statistics",
    "Machine learning": "tm_skill_machine_learning",
    "AI": "tm_skill_ai",
    "Bioinformatics": "tm_skill_bioinformatics",
    "Sequencing": "tm_skill_sequencing",
    "GIS": "tm_skill_gis",
    "Remote sensing": "tm_skill_remote_sensing",
    "Fieldwork": "tm_skill_fieldwork",
    "Wet lab": "tm_skill_wet_lab",
    "Microscopy": "tm_skill_microscopy",
    "Modeling": "tm_skill_modeling",
    "Data analysis": "tm_skill_data_analysis",
}


def run_topic_keyword_analysis(
    df: pd.DataFrame,
    processed_dir: Path,
    figures_dir: Path,
) -> dict[str, pd.DataFrame]:
    processed_dir.mkdir(parents=True, exist_ok=True)
    figures_dir.mkdir(parents=True, exist_ok=True)

    corpus = build_clean_text_corpus(df)
    corpus.to_csv(processed_dir / "cleaned_text_corpus.csv", index=False)

    keywords_region = extract_top_keywords(corpus, group_col="region", top_n=25)
    keywords_discipline = extract_top_keywords(corpus, group_col="discipline", top_n=25)
    bigrams_region = extract_top_bigrams(corpus, group_col="region", top_n=20)
    theme_assignments = assign_theme_groups(corpus)
    theme_trends = build_theme_trends(theme_assignments)

    keywords_region.to_csv(processed_dir / "keyword_frequency_by_region.csv", index=False)
    keywords_discipline.to_csv(processed_dir / "keyword_frequency_by_discipline.csv", index=False)
    bigrams_region.to_csv(processed_dir / "top_bigrams_by_region.csv", index=False)
    theme_assignments.to_csv(processed_dir / "job_theme_assignments.csv", index=False)
    theme_trends.to_csv(processed_dir / "theme_trends_2020_2025.csv", index=False)

    create_skill_heatmap_by_region(df, figures_dir / "skill_demand_heatmap_by_region.png")
    create_theme_stack_by_region(theme_assignments, figures_dir / "research_themes_by_region.png")
    create_theme_trend_chart(theme_trends, figures_dir / "theme_trends_2020_2025.png")

    return {
        "corpus": corpus,
        "keyword_frequency_by_region": keywords_region,
        "keyword_frequency_by_discipline": keywords_discipline,
        "top_bigrams_by_region": bigrams_region,
        "job_theme_assignments": theme_assignments,
        "theme_trends_2020_2025": theme_trends,
    }


def build_clean_text_corpus(df: pd.DataFrame) -> pd.DataFrame:
    corpus = df[
        [
            "duplicate_group_id",
            "year",
            "region",
            "discipline",
            "title",
            "full_text",
            "responsibilities_text",
            "qualifications_text",
            "research_area_text",
        ]
    ].copy()
    corpus["raw_text"] = corpus[
        ["title", "full_text", "responsibilities_text", "qualifications_text", "research_area_text"]
    ].fillna("").agg(" ".join, axis=1)
    corpus["clean_text"] = corpus["raw_text"].map(normalize_text)
    corpus["tokens"] = corpus["clean_text"].map(tokenize_text)
    corpus["bigrams"] = corpus["tokens"].map(build_bigrams)
    return corpus


def normalize_text(text: str) -> str:
    text = text.lower()
    text = re.sub(r"[^a-z0-9\-\s]", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def tokenize_text(text: str) -> list[str]:
    tokens = []
    for token in text.split():
        if token in STOPWORDS:
            continue
        if len(token) <= 2 and token not in {"ai", "r"}:
            continue
        tokens.append(token)
    return tokens


def build_bigrams(tokens: list[str]) -> list[str]:
    return [f"{tokens[index]} {tokens[index + 1]}" for index in range(len(tokens) - 1)]


def extract_top_keywords(corpus: pd.DataFrame, group_col: str, top_n: int = 20) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for group, subset in corpus.groupby(group_col, dropna=False):
        counts = Counter(token for tokens in subset["tokens"] for token in tokens)
        for keyword, count in counts.most_common(top_n):
            rows.append({"group": group, "keyword": keyword, "count": count})
    return pd.DataFrame(rows).sort_values(["group", "count"], ascending=[True, False]).reset_index(drop=True)


def extract_top_bigrams(corpus: pd.DataFrame, group_col: str, top_n: int = 15) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for group, subset in corpus.groupby(group_col, dropna=False):
        counts = Counter(
            bigram for bigrams in subset["bigrams"] for bigram in bigrams if not bigram_starts_with_stopword(bigram)
        )
        for bigram, count in counts.most_common(top_n):
            rows.append({"group": group, "bigram": bigram, "count": count})
    return pd.DataFrame(rows).sort_values(["group", "count"], ascending=[True, False]).reset_index(drop=True)


def bigram_starts_with_stopword(bigram: str) -> bool:
    first, second = bigram.split()
    return (
        first in STOPWORDS
        or second in STOPWORDS
        or any(token.isdigit() for token in (first, second))
        or first in {"usd", "eur", "aud", "cad", "gbp", "chf"}
        or second in {"usd", "eur", "aud", "cad", "gbp", "chf"}
    )


def assign_theme_groups(corpus: pd.DataFrame) -> pd.DataFrame:
    assignments = corpus[["duplicate_group_id", "year", "region", "discipline"]].copy()
    text_series = corpus["clean_text"]

    score_columns: list[str] = []
    for theme, patterns in THEME_GROUPS.items():
        score_col = f"{theme}__score"
        assignments[score_col] = text_series.map(lambda text, pats=patterns: count_phrase_hits(text, pats))
        assignments[theme] = assignments[score_col] > 0
        score_columns.append(score_col)

    assignments["assigned_themes"] = assignments.apply(
        lambda row: format_assigned_themes(row, score_columns),
        axis=1,
    )
    assignments["primary_theme"] = assignments.apply(select_primary_theme, axis=1)
    return assignments.drop(columns=score_columns)


def contains_any_phrase(text: str, phrases: list[str]) -> bool:
    return any(phrase in text for phrase in phrases)


def count_phrase_hits(text: str, phrases: list[str]) -> int:
    return sum(1 for phrase in phrases if phrase in text)


def format_assigned_themes(row: pd.Series, score_columns: list[str]) -> str:
    scored = []
    for theme, score_col in zip(THEME_GROUPS, score_columns):
        score = int(row[score_col])
        if score > 0:
            scored.append((theme, score))
    if not scored:
        return "Unclassified"
    scored.sort(key=lambda item: (-item[1], item[0]))
    return "; ".join(theme for theme, _ in scored)


def select_primary_theme(row: pd.Series) -> str:
    ranked = [(theme, row.get(f"{theme}__score", 0)) for theme in THEME_GROUPS]
    ranked = sorted(ranked, key=lambda item: (-item[1], item[0]))
    if ranked and ranked[0][1] > 0:
        return ranked[0][0]
    return "Unclassified"


def build_theme_trends(theme_assignments: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for theme in list(THEME_GROUPS) + ["Unclassified"]:
        if theme == "Unclassified":
            theme_series = theme_assignments["primary_theme"].eq("Unclassified")
        else:
            theme_series = theme_assignments[theme]
        trend = (
            theme_assignments.assign(theme_hit=theme_series)
            .groupby("year", dropna=False)["theme_hit"]
            .mean()
            .reset_index()
            .rename(columns={"theme_hit": "share"})
        )
        trend["theme"] = theme
        rows.append(trend)
    return pd.concat(rows, ignore_index=True).sort_values(["theme", "year"]).reset_index(drop=True)


def create_skill_heatmap_by_region(df: pd.DataFrame, output_path: Path) -> None:
    table = (
        df.groupby("region", dropna=False)[list(SKILL_COLUMNS.values())]
        .apply(lambda frame: frame.eq("yes").mean())
        .rename(columns={value: key for key, value in SKILL_COLUMNS.items()})
    )
    fig, ax = plt.subplots(figsize=(12, 5.5))
    sns.heatmap(
        table,
        cmap="YlGnBu",
        linewidths=0.4,
        linecolor="white",
        cbar_kws={"label": "Share of ads mentioning skill"},
        ax=ax,
    )
    ax.set_title("Skill Demand by Region", loc="left", fontweight="bold")
    ax.set_xlabel("")
    ax.set_ylabel("")
    fig.tight_layout()
    fig.savefig(output_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def create_theme_stack_by_region(theme_assignments: pd.DataFrame, output_path: Path) -> None:
    long_df = theme_assignments.melt(
        id_vars=["duplicate_group_id", "region"],
        value_vars=list(THEME_GROUPS.keys()),
        var_name="theme",
        value_name="theme_hit",
    )
    summary = (
        long_df.groupby(["region", "theme"], dropna=False)["theme_hit"]
        .mean()
        .reset_index(name="share")
    )
    pivot = summary.pivot(index="region", columns="theme", values="share").fillna(0.0)

    fig, ax = plt.subplots(figsize=(12, 6))
    bottom = pd.Series(0.0, index=pivot.index)
    colors = sns.color_palette("Set2", n_colors=len(pivot.columns))
    for color, theme in zip(colors, pivot.columns):
        ax.bar(pivot.index, pivot[theme], bottom=bottom, label=theme, color=color, width=0.75)
        bottom += pivot[theme]

    ax.set_title("Research Theme Distribution by Region", loc="left", fontweight="bold")
    ax.set_ylabel("Share of ads")
    ax.set_xlabel("")
    ax.tick_params(axis="x", rotation=25)
    ax.legend(frameon=False, bbox_to_anchor=(1.02, 1.0), loc="upper left")
    fig.tight_layout()
    fig.savefig(output_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def create_theme_trend_chart(theme_trends: pd.DataFrame, output_path: Path) -> None:
    fig, ax = plt.subplots(figsize=(12, 6))
    plot_df = theme_trends[theme_trends["theme"] != "Unclassified"].copy()
    sns.lineplot(
        data=plot_df,
        x="year",
        y="share",
        hue="theme",
        marker="o",
        linewidth=2.0,
        ax=ax,
    )
    ax.set_title("Research Theme Trends, 2020-2025", loc="left", fontweight="bold")
    ax.set_ylabel("Share of ads")
    ax.set_xlabel("Year")
    ax.legend(frameon=False, bbox_to_anchor=(1.02, 1.0), loc="upper left")
    fig.tight_layout()
    fig.savefig(output_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
