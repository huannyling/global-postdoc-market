from __future__ import annotations

from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns


sns.set_theme(style="whitegrid", context="paper")
mpl.rcParams.update(
    {
        "font.size": 9,
        "axes.titlesize": 11,
        "axes.labelsize": 9,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "legend.fontsize": 8,
        "figure.titlesize": 14,
    }
)

REGION_ORDER = ["Europe", "North America", "Asia", "Oceania", "South America", "Africa", "Middle East"]
REGION_COLORS = {
    "Europe": "#2F5D8C",
    "North America": "#C46A3A",
    "Asia": "#4F8A5B",
    "Oceania": "#8A9A3D",
    "South America": "#A44A6A",
    "Africa": "#6A4C93",
    "Middle East": "#C08B2C",
    "Unknown": "#AAAAAA",
}
DISCIPLINE_COLORS = {
    "Life Sciences": "#3D7EA6",
    "Health and Medicine": "#D8572A",
    "Environmental Sciences": "#4F8A5B",
    "Computer Science": "#6A4C93",
    "Physical Sciences": "#577590",
    "Engineering": "#BC6C25",
    "Social Sciences": "#B56576",
    "Economics": "#7F5539",
    "Mathematics": "#5E548E",
    "Other / Unspecified": "#9AA0A6",
}
COUNTRY_COORDS = {
    "Australia": (134.0, -25.0),
    "Austria": (14.5, 47.6),
    "Belgium": (4.7, 50.8),
    "Brazil": (-51.9, -14.2),
    "Canada": (-106.3, 56.1),
    "Chile": (-71.5, -35.7),
    "China": (104.2, 35.9),
    "Colombia": (-74.3, 4.6),
    "Denmark": (9.5, 56.0),
    "Egypt": (30.8, 26.8),
    "Finland": (25.7, 61.9),
    "France": (2.2, 46.2),
    "Germany": (10.4, 51.2),
    "Ghana": (-1.0, 7.9),
    "Ireland": (-8.2, 53.4),
    "Israel": (35.0, 31.0),
    "Japan": (138.3, 36.2),
    "Luxembourg": (6.1, 49.8),
    "Mexico": (-102.6, 23.6),
    "Netherlands": (5.3, 52.1),
    "New Zealand": (174.9, -40.9),
    "Norway": (8.5, 60.5),
    "Portugal": (-8.2, 39.4),
    "Qatar": (51.2, 25.3),
    "Saudi Arabia": (45.1, 23.9),
    "Singapore": (103.8, 1.35),
    "South Africa": (22.9, -30.6),
    "South Korea": (127.8, 36.5),
    "Spain": (-3.7, 40.5),
    "Sweden": (18.6, 60.1),
    "Switzerland": (8.2, 46.8),
    "United Kingdom": (-3.4, 55.4),
    "United States": (-98.6, 39.8),
}
SKILL_COLUMNS = [
    "tm_skill_python",
    "tm_skill_r",
    "tm_skill_matlab",
    "tm_skill_linux",
    "tm_skill_statistics",
    "tm_skill_machine_learning",
    "tm_skill_ai",
    "tm_skill_bioinformatics",
    "tm_skill_sequencing",
    "tm_skill_gis",
    "tm_skill_remote_sensing",
    "tm_skill_fieldwork",
    "tm_skill_wet_lab",
    "tm_skill_microscopy",
    "tm_skill_modeling",
    "tm_skill_data_analysis",
]
THEME_COLUMNS = [
    "tm_theme_life_sciences",
    "tm_theme_health_medicine",
    "tm_theme_ecology_environment_climate",
    "tm_theme_computer_science_ai",
    "tm_theme_physical_sciences",
    "tm_theme_engineering",
    "tm_theme_social_sciences",
    "tm_theme_economics",
    "tm_theme_interdisciplinary",
]


def generate_all_figures(df: pd.DataFrame, figures_dir: Path, tables_dir: Path | None = None) -> None:
    figures_dir.mkdir(parents=True, exist_ok=True)
    tables_path = tables_dir or figures_dir / "plot_tables"
    tables_path.mkdir(parents=True, exist_ok=True)
    panels_dir = figures_dir / "panels"
    panels_dir.mkdir(exist_ok=True)

    figure_one_tables = build_figure_one_tables(df)
    figure_two_tables = build_figure_two_tables(df)

    save_tables(figure_one_tables, tables_path, "figure_1")
    save_tables(figure_two_tables, tables_path, "figure_2")

    create_figure_one(figure_one_tables, figures_dir, panels_dir)
    create_figure_two(figure_two_tables, figures_dir, panels_dir)


def build_figure_one_tables(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    country_counts = (
        df.groupby(["country", "region"], dropna=False)
        .size()
        .reset_index(name="postings")
        .assign(longitude=lambda x: x["country"].map(lambda c: COUNTRY_COORDS.get(c, (0.0, 0.0))[0]))
        .assign(latitude=lambda x: x["country"].map(lambda c: COUNTRY_COORDS.get(c, (0.0, 0.0))[1]))
        .sort_values("postings", ascending=False)
    )

    region_volume = (
        df.groupby("region", dropna=False)
        .size()
        .reset_index(name="postings")
        .assign(region=lambda x: pd.Categorical(x["region"], categories=REGION_ORDER, ordered=True))
        .sort_values("region")
    )

    discipline_region = (
        df.groupby(["region", "discipline"], dropna=False)
        .size()
        .reset_index(name="postings")
        .assign(region=lambda x: pd.Categorical(x["region"], categories=REGION_ORDER, ordered=True))
        .sort_values(["region", "postings"], ascending=[True, False])
    )
    discipline_region["share"] = discipline_region.groupby("region")["postings"].transform(lambda s: s / s.sum())

    transparency = (
        df.assign(
            salary_transparency=df["salary_listed"].eq("yes"),
            contract_transparency=df["contract_text"].fillna("Unknown").ne("Unknown"),
            benefits_transparency=df["tm_benefits_mentioned"].eq("yes"),
        )
        .groupby("region", dropna=False)[["salary_transparency", "contract_transparency", "benefits_transparency"]]
        .mean()
        .reset_index()
        .assign(region=lambda x: pd.Categorical(x["region"], categories=REGION_ORDER, ordered=True))
        .sort_values("region")
        .melt(id_vars="region", var_name="metric", value_name="share")
    )

    annual = (
        df.assign(salary_transparency=df["salary_listed"].eq("yes"))
        .groupby("year", dropna=False)
        .agg(postings=("title", "size"), salary_transparency=("salary_transparency", "mean"))
        .reset_index()
        .sort_values("year")
    )

    return {
        "panel_a_world_map": country_counts,
        "panel_b_region_volume": region_volume,
        "panel_c_discipline_region_share": discipline_region,
        "panel_d_transparency_region": transparency,
        "panel_e_annual_trend": annual,
    }


def build_figure_two_tables(df: pd.DataFrame) -> dict[str, pd.DataFrame]:
    salary_country = (
        df.dropna(subset=["salary_annual_usd", "cost_index"])
        .groupby(["country", "region"], dropna=False)
        .agg(
            median_salary_annual_usd=("salary_annual_usd", "median"),
            median_cost_index=("cost_index", "median"),
            postings=("title", "size"),
        )
        .reset_index()
        .sort_values("postings", ascending=False)
    )

    real_salary_region = (
        df.dropna(subset=["salary_real_usd"])
        .groupby("region", dropna=False)
        .agg(median_real_salary=("salary_real_usd", "median"), postings=("title", "size"))
        .reset_index()
        .assign(region=lambda x: pd.Categorical(x["region"], categories=REGION_ORDER, ordered=True))
        .sort_values("region")
    )

    support_rates = (
        df.assign(
            visa=df["tm_visa_sponsorship_mentioned"].eq("yes"),
            relocation=df["tm_relocation_support_mentioned"].eq("yes"),
            benefits=df["tm_benefits_mentioned"].eq("yes"),
        )
        .groupby("region", dropna=False)[["visa", "relocation", "benefits"]]
        .mean()
        .reset_index()
        .assign(region=lambda x: pd.Categorical(x["region"], categories=REGION_ORDER, ordered=True))
        .sort_values("region")
        .melt(id_vars="region", var_name="metric", value_name="share")
    )

    top_disciplines = df["discipline"].value_counts().head(8).index
    skill_heatmap = (
        df[df["discipline"].isin(top_disciplines)]
        .groupby("discipline", dropna=False)[SKILL_COLUMNS]
        .apply(lambda frame: frame.eq("yes").mean())
        .reset_index()
        .melt(id_vars="discipline", var_name="skill", value_name="share")
    )
    skill_heatmap["skill"] = skill_heatmap["skill"].str.replace("tm_skill_", "", regex=False).str.replace("_", " ").str.title()

    theme_distribution = (
        df.groupby("region", dropna=False)[THEME_COLUMNS]
        .apply(lambda frame: frame.eq("yes").mean())
        .reset_index()
        .melt(id_vars="region", var_name="theme", value_name="share")
    )
    theme_distribution["theme"] = (
        theme_distribution["theme"]
        .str.replace("tm_theme_", "", regex=False)
        .str.replace("_", " ", regex=False)
        .str.title()
    )
    theme_distribution["region"] = pd.Categorical(theme_distribution["region"], categories=REGION_ORDER, ordered=True)
    theme_distribution = theme_distribution.sort_values(["region", "theme"])

    return {
        "panel_a_salary_cost": salary_country,
        "panel_b_real_salary_region": real_salary_region,
        "panel_c_support_rates_region": support_rates,
        "panel_d_skills_heatmap": skill_heatmap,
        "panel_e_theme_distribution": theme_distribution,
    }


def create_figure_one(tables: dict[str, pd.DataFrame], figures_dir: Path, panels_dir: Path) -> None:
    fig = plt.figure(figsize=(17, 13))
    mosaic = """
    AAB
    CCD
    EED
    """
    axes = fig.subplot_mosaic(mosaic, gridspec_kw={"wspace": 0.35, "hspace": 0.45})

    draw_world_map_panel(axes["A"], tables["panel_a_world_map"], "A. Global distribution of postdoctoral ads")
    save_single_panel(lambda ax: draw_world_map_panel(ax, tables["panel_a_world_map"], "A. Global distribution of postdoctoral ads"), panels_dir / "figure_1_panel_a_world_map.png", (8, 4.8))

    draw_region_volume_panel(axes["B"], tables["panel_b_region_volume"], "B. Posting volume by region")
    save_single_panel(lambda ax: draw_region_volume_panel(ax, tables["panel_b_region_volume"], "B. Posting volume by region"), panels_dir / "figure_1_panel_b_region_volume.png", (6, 4.8))

    draw_discipline_region_panel(axes["C"], tables["panel_c_discipline_region_share"], "C. Discipline composition by region")
    save_single_panel(lambda ax: draw_discipline_region_panel(ax, tables["panel_c_discipline_region_share"], "C. Discipline composition by region"), panels_dir / "figure_1_panel_c_discipline_region_share.png", (8, 4.8))

    draw_transparency_panel(axes["D"], tables["panel_d_transparency_region"], "D. Transparency metrics by region")
    save_single_panel(lambda ax: draw_transparency_panel(ax, tables["panel_d_transparency_region"], "D. Transparency metrics by region"), panels_dir / "figure_1_panel_d_transparency_region.png", (6, 5.0))

    draw_annual_trend_panel(axes["E"], tables["panel_e_annual_trend"], "E. Annual trend in postings and salary transparency")
    save_single_panel(lambda ax: draw_annual_trend_panel(ax, tables["panel_e_annual_trend"], "E. Annual trend in postings and salary transparency"), panels_dir / "figure_1_panel_e_annual_trend.png", (8, 4.8))

    fig.suptitle("Figure 1. Global Structure of the Postdoctoral Market", y=0.98)
    fig.savefig(figures_dir / "figure_1_global_structure.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def create_figure_two(tables: dict[str, pd.DataFrame], figures_dir: Path, panels_dir: Path) -> None:
    fig = plt.figure(figsize=(17, 13))
    mosaic = """
    AAB
    CCD
    EED
    """
    axes = fig.subplot_mosaic(mosaic, gridspec_kw={"wspace": 0.4, "hspace": 0.45})

    draw_salary_cost_panel(axes["A"], tables["panel_a_salary_cost"], "A. Median salary versus cost of living")
    save_single_panel(lambda ax: draw_salary_cost_panel(ax, tables["panel_a_salary_cost"], "A. Median salary versus cost of living"), panels_dir / "figure_2_panel_a_salary_cost.png", (8, 4.8))

    draw_real_salary_region_panel(axes["B"], tables["panel_b_real_salary_region"], "B. Cost-of-living-adjusted salary by region")
    save_single_panel(lambda ax: draw_real_salary_region_panel(ax, tables["panel_b_real_salary_region"], "B. Cost-of-living-adjusted salary by region"), panels_dir / "figure_2_panel_b_real_salary_region.png", (6, 4.8))

    draw_support_rates_panel(axes["C"], tables["panel_c_support_rates_region"], "C. Support-related mentions by region")
    save_single_panel(lambda ax: draw_support_rates_panel(ax, tables["panel_c_support_rates_region"], "C. Support-related mentions by region"), panels_dir / "figure_2_panel_c_support_rates_region.png", (8, 4.8))

    draw_skills_heatmap_panel(axes["D"], tables["panel_d_skills_heatmap"], "D. Skills demand by discipline")
    save_single_panel(lambda ax: draw_skills_heatmap_panel(ax, tables["panel_d_skills_heatmap"], "D. Skills demand by discipline"), panels_dir / "figure_2_panel_d_skills_heatmap.png", (6.5, 5.3))

    draw_theme_distribution_panel(axes["E"], tables["panel_e_theme_distribution"], "E. Research theme distribution across regions")
    save_single_panel(lambda ax: draw_theme_distribution_panel(ax, tables["panel_e_theme_distribution"], "E. Research theme distribution across regions"), panels_dir / "figure_2_panel_e_theme_distribution.png", (8, 4.8))

    fig.suptitle("Figure 2. What Job Advertisements Reveal Beyond Salary", y=0.98)
    fig.savefig(figures_dir / "figure_2_beyond_salary.png", dpi=300, bbox_inches="tight")
    plt.close(fig)


def draw_world_map_panel(ax: plt.Axes, table: pd.DataFrame, title: str) -> None:
    table = table.copy()
    ax.set_title(title, loc="left", fontweight="bold")
    ax.set_xlim(-180, 180)
    ax.set_ylim(-60, 85)
    ax.set_facecolor("#F7F8FA")
    ax.grid(color="#D9DEE5", linewidth=0.5, alpha=0.6)
    ax.axhline(0, color="#D9DEE5", linewidth=0.6)
    ax.axvline(0, color="#D9DEE5", linewidth=0.6)
    scatter = ax.scatter(
        table["longitude"],
        table["latitude"],
        s=table["postings"] * 0.7,
        c=table["postings"],
        cmap="YlOrRd",
        alpha=0.85,
        edgecolors="white",
        linewidth=0.6,
    )
    for _, row in table.nlargest(8, "postings").iterrows():
        ax.text(row["longitude"] + 3, row["latitude"] + 2, row["country"], fontsize=7, color="#263238")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    plt.colorbar(scatter, ax=ax, shrink=0.75, pad=0.01, label="Postings")


def draw_region_volume_panel(ax: plt.Axes, table: pd.DataFrame, title: str) -> None:
    ax.set_title(title, loc="left", fontweight="bold")
    sns.barplot(
        data=table,
        y="region",
        x="postings",
        hue="region",
        palette=[REGION_COLORS.get(region, "#888888") for region in table["region"]],
        legend=False,
        ax=ax,
    )
    for container in ax.containers:
        ax.bar_label(container, fmt="%.0f", padding=3, fontsize=8)
    ax.set_xlabel("Number of postings")
    ax.set_ylabel("")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def draw_discipline_region_panel(ax: plt.Axes, table: pd.DataFrame, title: str) -> None:
    ax.set_title(title, loc="left", fontweight="bold")
    # Drop rows where region or discipline is NaN/Unknown to avoid matplotlib category errors
    t = table.dropna(subset=["region", "discipline"])
    t = t[t["region"].astype(str).ne("nan") & t["discipline"].astype(str).ne("nan")]
    if t.empty:
        ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
        return
    pivot = t.pivot_table(index="region", columns="discipline", values="share", aggfunc="sum").fillna(0.0)
    x_labels = pivot.index.astype(str).tolist()
    bottom = [0.0] * len(x_labels)
    for discipline in pivot.columns:
        values = pivot[discipline].values.tolist()
        ax.bar(
            x_labels,
            values,
            bottom=bottom,
            color=DISCIPLINE_COLORS.get(discipline, "#B0B7C3"),
            width=0.75,
            label=discipline,
        )
        bottom = [b + v for b, v in zip(bottom, values)]
    ax.set_ylim(0, 1)
    ax.set_ylabel("Share of postings")
    ax.set_xlabel("")
    ax.tick_params(axis="x", rotation=25)
    ax.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncol=3, frameon=False)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def draw_transparency_panel(ax: plt.Axes, table: pd.DataFrame, title: str) -> None:
    ax.set_title(title, loc="left", fontweight="bold")
    metric_labels = {
        "salary_transparency": "Salary",
        "contract_transparency": "Contract",
        "benefits_transparency": "Benefits",
    }
    table = table.copy()
    table["metric_label"] = table["metric"].map(metric_labels)
    sns.pointplot(
        data=table,
        y="region",
        x="share",
        hue="metric_label",
        dodge=0.45,
        linestyle="none",
        palette=["#2F5D8C", "#C46A3A", "#4F8A5B"],
        ax=ax,
    )
    ax.set_xlim(0, 1)
    ax.set_xlabel("Share of ads with information")
    ax.set_ylabel("")
    ax.legend(title="", frameon=False, loc="lower right")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def draw_annual_trend_panel(ax: plt.Axes, table: pd.DataFrame, title: str) -> None:
    ax.set_title(title, loc="left", fontweight="bold")
    ax2 = ax.twinx()
    ax.plot(table["year"], table["postings"], color="#2F5D8C", linewidth=2.3, marker="o")
    ax2.plot(table["year"], table["salary_transparency"], color="#C46A3A", linewidth=2.0, marker="s")
    for _, row in table.iterrows():
        ax.text(row["year"], row["postings"] + table["postings"].max() * 0.015, f"{int(row['postings'])}", ha="center", fontsize=7, color="#2F5D8C")
        ax2.text(row["year"], row["salary_transparency"] + 0.02, f"{row['salary_transparency']:.0%}", ha="center", fontsize=7, color="#C46A3A")
    ax.set_xlabel("Year")
    ax.set_ylabel("Total postings", color="#2F5D8C")
    ax2.set_ylabel("Salary transparency", color="#C46A3A")
    ax2.set_ylim(0, 1)
    ax.spines["top"].set_visible(False)
    ax2.spines["top"].set_visible(False)


def draw_salary_cost_panel(ax: plt.Axes, table: pd.DataFrame, title: str) -> None:
    ax.set_title(title, loc="left", fontweight="bold")
    table = table[table["region"].notna() & table["region"].astype(str).ne("Unknown")]
    if table.empty:
        ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
        return
    known_regions = [r for r in table["region"].unique() if r in REGION_COLORS]
    palette = {r: REGION_COLORS[r] for r in known_regions}
    sns.scatterplot(
        data=table,
        x="median_cost_index",
        y="median_salary_annual_usd",
        hue="region",
        size="postings",
        sizes=(30, 260),
        palette=palette,
        alpha=0.82,
        linewidth=0.5,
        edgecolor="white",
        ax=ax,
    )
    for _, row in table.nlargest(8, "postings").iterrows():
        ax.text(row["median_cost_index"] + 0.7, row["median_salary_annual_usd"] + 600, row["country"], fontsize=7)
    ax.set_xlabel("Median cost-of-living index")
    ax.set_ylabel("Median annual salary (USD)")
    ax.legend(frameon=False, ncol=2, loc="lower right")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def draw_real_salary_region_panel(ax: plt.Axes, table: pd.DataFrame, title: str) -> None:
    ax.set_title(title, loc="left", fontweight="bold")
    sns.barplot(
        data=table,
        y="region",
        x="median_real_salary",
        hue="region",
        palette=[REGION_COLORS.get(region, "#888888") for region in table["region"]],
        legend=False,
        ax=ax,
    )
    for container in ax.containers:
        ax.bar_label(container, fmt="%.0f", padding=3, fontsize=8)
    ax.set_xlabel("Median cost-adjusted salary")
    ax.set_ylabel("")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def draw_support_rates_panel(ax: plt.Axes, table: pd.DataFrame, title: str) -> None:
    ax.set_title(title, loc="left", fontweight="bold")
    label_map = {"visa": "Visa support", "relocation": "Relocation", "benefits": "Benefits"}
    table = table.copy()
    table["metric_label"] = table["metric"].map(label_map)
    sns.barplot(
        data=table,
        x="region",
        y="share",
        hue="metric_label",
        palette=["#6A4C93", "#C08B2C", "#4F8A5B"],
        ax=ax,
    )
    ax.set_ylim(0, 1)
    ax.set_xlabel("")
    ax.set_ylabel("Mention rate")
    ax.tick_params(axis="x", rotation=25)
    ax.legend(title="", frameon=False, ncol=3, loc="upper center")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def draw_skills_heatmap_panel(ax: plt.Axes, table: pd.DataFrame, title: str) -> None:
    ax.set_title(title, loc="left", fontweight="bold")
    t = table.dropna(subset=["discipline", "skill"])
    t = t[t["discipline"].astype(str).ne("nan")]
    if t.empty:
        ax.text(0.5, 0.5, "No data", ha="center", va="center", transform=ax.transAxes)
        return
    pivot = t.pivot_table(index="discipline", columns="skill", values="share", aggfunc="mean").fillna(0.0)
    sns.heatmap(
        pivot,
        cmap="YlGnBu",
        vmin=0,
        vmax=max(0.4, float(pivot.max().max())),
        linewidths=0.4,
        linecolor="white",
        cbar_kws={"label": "Share mentioning skill"},
        ax=ax,
    )
    ax.set_xlabel("")
    ax.set_ylabel("")


def draw_theme_distribution_panel(ax: plt.Axes, table: pd.DataFrame, title: str) -> None:
    ax.set_title(title, loc="left", fontweight="bold")
    top_themes = (
        table.groupby("theme", dropna=False)["share"]
        .mean()
        .sort_values(ascending=False)
        .head(6)
        .index
    )
    filtered = table[table["theme"].isin(top_themes)].copy()
    sns.lineplot(
        data=filtered,
        x="region",
        y="share",
        hue="theme",
        marker="o",
        linewidth=2.0,
        ax=ax,
    )
    ax.set_xlabel("")
    ax.set_ylabel("Share of ads")
    ax.tick_params(axis="x", rotation=25)
    ax.legend(title="", frameon=False, ncol=2, loc="upper right")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def save_tables(tables: dict[str, pd.DataFrame], tables_dir: Path, prefix: str) -> None:
    for panel_name, table in tables.items():
        table.to_csv(tables_dir / f"{prefix}_{panel_name}.csv", index=False)


def save_single_panel(draw_fn, output_path: Path, figsize: tuple[float, float]) -> None:
    fig, ax = plt.subplots(figsize=figsize)
    draw_fn(ax)
    fig.subplots_adjust(left=0.12, right=0.98, top=0.92, bottom=0.16)
    fig.savefig(output_path, dpi=300, bbox_inches="tight")
    plt.close(fig)
