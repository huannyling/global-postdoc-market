from __future__ import annotations

from pathlib import Path

import cartopy.crs as ccrs
import cartopy.io.shapereader as shpreader
import matplotlib as mpl
import matplotlib.pyplot as plt
import pandas as pd
from matplotlib.patches import Patch


MAP_COUNTRY_OVERRIDES = {
    "United States": "United States of America",
    "South Korea": "South Korea",
}
FALLBACK_POINT_COORDS = {
    "Singapore": (103.8, 1.35),
}

LOW_COUNT_THRESHOLD = 40
TRANSPARENCY_THRESHOLD = 50


def generate_world_maps(df: pd.DataFrame, figures_dir: Path, output_csv: Path) -> pd.DataFrame:
    figures_dir.mkdir(parents=True, exist_ok=True)
    summary = build_country_summary_for_maps(df)
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    summary.to_csv(output_csv, index=False)

    create_world_map_counts(summary, figures_dir / "world_map_counts.png")
    create_world_map_transparency(summary, figures_dir / "world_map_transparency.png")
    return summary


def build_country_summary_for_maps(df: pd.DataFrame) -> pd.DataFrame:
    summary = (
        df.assign(
            salary_transparency=df["salary_listed"].eq("yes"),
            contract_transparency=df["contract_text"].fillna("Unknown").ne("Unknown"),
            benefits_transparency=df["tm_benefits_mentioned"].eq("yes"),
        )
        .groupby(["country", "region"], dropna=False)
        .agg(
            postings=("title", "size"),
            salary_transparency_rate=("salary_transparency", "mean"),
            contract_transparency_rate=("contract_transparency", "mean"),
            benefits_transparency_rate=("benefits_transparency", "mean"),
        )
        .reset_index()
    )
    summary["map_country"] = summary["country"].map(lambda x: MAP_COUNTRY_OVERRIDES.get(x, x))
    summary["low_count_flag"] = summary["postings"] < LOW_COUNT_THRESHOLD
    summary["transparency_sample_sufficient"] = summary["postings"] >= TRANSPARENCY_THRESHOLD

    natural_earth_names = load_natural_earth_country_names()
    summary["in_map_dataset"] = summary["map_country"].isin(natural_earth_names)
    summary["point_marker_used"] = summary["country"].isin(FALLBACK_POINT_COORDS)
    summary["map_notes"] = summary.apply(build_map_note, axis=1)
    return summary.sort_values(["postings", "country"], ascending=[False, True]).reset_index(drop=True)


def build_map_note(row: pd.Series) -> str:
    notes = []
    if not row["in_map_dataset"]:
        notes.append("country_not_in_polygon_layer")
    if row.get("point_marker_used", False):
        notes.append("plotted_as_point_marker")
    if row["low_count_flag"]:
        notes.append("low_count")
    if not row["transparency_sample_sufficient"]:
        notes.append("low_transparency_sample")
    return ";".join(notes)


def load_natural_earth_country_names() -> set[str]:
    shapefile = shpreader.natural_earth(resolution="110m", category="cultural", name="admin_0_countries")
    reader = shpreader.Reader(shapefile)
    return {record.attributes["NAME_LONG"] for record in reader.records()} | {
        record.attributes["NAME"] for record in reader.records()
    }


def create_world_map_counts(summary: pd.DataFrame, output_path: Path) -> None:
    fig = plt.figure(figsize=(15, 8))
    ax = plt.axes(projection=ccrs.Robinson())
    ax.set_title("Postdoctoral Job Counts by Country, 2020-2025", loc="left", fontweight="bold", fontsize=14)
    draw_country_choropleth(
        ax=ax,
        summary=summary,
        value_column="postings",
        cmap_name="YlOrRd",
        legend_label="Total postings",
        use_transparency_filter=False,
    )
    fig.savefig(output_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def create_world_map_transparency(summary: pd.DataFrame, output_path: Path) -> None:
    fig = plt.figure(figsize=(15, 8))
    ax = plt.axes(projection=ccrs.Robinson())
    ax.set_title("Salary Transparency Rate by Country, 2020-2025", loc="left", fontweight="bold", fontsize=14)
    draw_country_choropleth(
        ax=ax,
        summary=summary,
        value_column="salary_transparency_rate",
        cmap_name="viridis",
        legend_label="Salary transparency rate",
        use_transparency_filter=True,
    )
    fig.savefig(output_path, dpi=300, bbox_inches="tight")
    plt.close(fig)


def draw_country_choropleth(
    ax,
    summary: pd.DataFrame,
    value_column: str,
    cmap_name: str,
    legend_label: str,
    use_transparency_filter: bool,
) -> None:
    ax.set_global()
    ax.coastlines(color="#8A94A6", linewidth=0.4)
    ax.set_frame_on(False)
    cmap = mpl.cm.get_cmap(cmap_name)

    if use_transparency_filter:
        valid = summary[summary["transparency_sample_sufficient"] & summary["in_map_dataset"]].copy()
    else:
        valid = summary[~summary["low_count_flag"] & summary["in_map_dataset"]].copy()

    vmin = float(valid[value_column].min()) if not valid.empty else 0.0
    vmax = float(valid[value_column].max()) if not valid.empty else 1.0
    if vmin == vmax:
        vmax = vmin + 1.0
    norm = mpl.colors.Normalize(vmin=vmin, vmax=vmax)

    value_lookup = valid.set_index("map_country")[value_column].to_dict()
    low_count_lookup = summary.set_index("map_country")["low_count_flag"].to_dict()
    sufficient_lookup = summary.set_index("map_country")["transparency_sample_sufficient"].to_dict()

    shapefile = shpreader.natural_earth(resolution="110m", category="cultural", name="admin_0_countries")
    for record in shpreader.Reader(shapefile).records():
        country_name = record.attributes["NAME_LONG"]
        fallback_name = record.attributes["NAME"]
        lookup_name = country_name if country_name in value_lookup or country_name in low_count_lookup else fallback_name

        if lookup_name in value_lookup:
            facecolor = cmap(norm(value_lookup[lookup_name]))
            edgecolor = "#F8FAFC"
            linewidth = 0.35
            zorder = 2
        elif lookup_name in low_count_lookup and low_count_lookup.get(lookup_name, False):
            facecolor = "#D9DEE5"
            edgecolor = "#FFFFFF"
            linewidth = 0.35
            zorder = 1
        elif use_transparency_filter and lookup_name in sufficient_lookup and not sufficient_lookup.get(lookup_name, False):
            facecolor = "#E6E9EF"
            edgecolor = "#FFFFFF"
            linewidth = 0.35
            zorder = 1
        else:
            facecolor = "#F4F5F7"
            edgecolor = "#FFFFFF"
            linewidth = 0.3
            zorder = 0

        ax.add_geometries(
            [record.geometry],
            ccrs.PlateCarree(),
            facecolor=facecolor,
            edgecolor=edgecolor,
            linewidth=linewidth,
            zorder=zorder,
        )

    sm = mpl.cm.ScalarMappable(norm=norm, cmap=cmap)
    sm.set_array([])
    cbar = plt.colorbar(sm, ax=ax, orientation="horizontal", fraction=0.04, pad=0.03, shrink=0.72)
    cbar.set_label(legend_label)

    low_count_countries = summary.loc[summary["low_count_flag"], "country"].tolist()
    transparency_limited = summary.loc[~summary["transparency_sample_sufficient"], "country"].tolist()
    note_lines = []
    if low_count_countries:
        note_lines.append(f"Low-count countries (<{LOW_COUNT_THRESHOLD}) shown in gray: {', '.join(low_count_countries[:8])}" + (" ..." if len(low_count_countries) > 8 else ""))
    if use_transparency_filter and transparency_limited:
        note_lines.append(f"Countries with n<{TRANSPARENCY_THRESHOLD} excluded from transparency scale: {', '.join(transparency_limited[:8])}" + (" ..." if len(transparency_limited) > 8 else ""))
    if note_lines:
        ax.text(
            0.01,
            -0.08,
            "\n".join(note_lines),
            transform=ax.transAxes,
            fontsize=8,
            va="top",
            ha="left",
            color="#475467",
        )

    point_rows = summary.loc[~summary["in_map_dataset"] & summary["country"].isin(FALLBACK_POINT_COORDS)].copy()
    if use_transparency_filter:
        point_rows = point_rows[point_rows["transparency_sample_sufficient"]]
    for _, row in point_rows.iterrows():
        lon, lat = FALLBACK_POINT_COORDS[row["country"]]
        value = row[value_column]
        color = cmap(norm(value)) if pd.notna(value) else "#808080"
        ax.scatter(
            lon,
            lat,
            s=50,
            marker="s",
            color=color,
            edgecolor="white",
            linewidth=0.5,
            transform=ccrs.PlateCarree(),
            zorder=3,
        )
        ax.text(lon + 4, lat + 2, row["country"], transform=ccrs.PlateCarree(), fontsize=7, color="#263238")

    legend_items = [Patch(facecolor="#D9DEE5", edgecolor="#FFFFFF", label=f"Low count (<{LOW_COUNT_THRESHOLD})")]
    if use_transparency_filter:
        legend_items.append(Patch(facecolor="#E6E9EF", edgecolor="#FFFFFF", label=f"Transparency n<{TRANSPARENCY_THRESHOLD}"))
    if not point_rows.empty:
        legend_items.append(Patch(facecolor="#9AA4B2", edgecolor="#FFFFFF", label="Microstate shown as point"))
    ax.legend(handles=legend_items, loc="lower left", frameon=False, fontsize=8)
