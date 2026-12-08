"""Exploratory figures for the CO weekday/weekend study.

Reads the processed dataset and saves PNG figures to figures/. Nothing here
modifies the data. The figures are exploratory: daily means use every day
with at least one valid hour, because the minimum-hours rule for the
statistical analysis has not been decided yet.

Usage (from the project root):
    python -m src.plots
"""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # render to files only; no window is opened

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.cleaning import PROCESSED_CSV_PATH, PROJECT_ROOT

FIGURES_DIR = PROJECT_ROOT / "figures"

CO_COLUMN = "CO(GT)"
CO_AXIS_LABEL = "CO concentration (mg/m³)"
SOURCE_NOTE = (
    "Data: Air Quality dataset, UCI Machine Learning Repository "
    "(doi:10.24432/C59K5F). Reference analyzer, hourly averages."
)

DAY_TYPE_ORDER = ["Weekday", "Weekend"]
DAY_TYPE_COLORS = {"Weekday": "#257de0", "Weekend": "#f47230"}
DAY_TYPE_LINESTYLES = {"Weekday": "-", "Weekend": "--"}
DAY_TYPE_MARKERS = {"Weekday": "o", "Weekend": "s"}
SINGLE_SERIES_COLOR = "#257de0"
TEXT_SECONDARY = "#666666"
GRID_COLOR = "#e7e7e7"
AXIS_COLOR = "#c2c2c2"


def load_processed(path: Path) -> pd.DataFrame:
    """Read the processed dataset, restoring the datetime column type."""
    return pd.read_csv(path, parse_dates=["datetime"])


def label_day_type(timestamps: pd.Series) -> pd.Series:
    """Label each timestamp as 'Weekday' (Monday-Friday) or 'Weekend'.

    Provisional rule for exploration: Saturday and Sunday are weekend days
    and public holidays are not treated specially. The rule used in the
    statistical analysis is decided in Stage 5.
    """
    is_weekend = timestamps.dt.day_of_week >= 5  # Monday is 0, Sunday is 6
    return is_weekend.map({True: "Weekend", False: "Weekday"})


def daily_co_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Summarize CO(GT) per calendar day, for exploratory plots.

    Returns one row per calendar day in the data, indexed by date, with
    'mean_co' (mean of the valid hours, NaN if none), 'valid_hours' and
    'day_type'.
    """
    by_day = df.set_index("datetime")[CO_COLUMN].resample("D")
    summary = pd.DataFrame({"mean_co": by_day.mean(), "valid_hours": by_day.count()})
    summary["day_type"] = label_day_type(summary.index.to_series())
    return summary


def _style_axes(ax: plt.Axes) -> None:
    """Apply a quiet, consistent style: light grid, no top/right frame."""
    ax.spines[["top", "right"]].set_visible(False)
    ax.spines[["left", "bottom"]].set_color(AXIS_COLOR)
    ax.tick_params(colors=TEXT_SECONDARY, labelsize=9)
    ax.yaxis.label.set_color(TEXT_SECONDARY)
    ax.xaxis.label.set_color(TEXT_SECONDARY)
    ax.grid(axis="y", color=GRID_COLOR, linewidth=0.8)
    ax.set_axisbelow(True)


def _add_titles(fig: plt.Figure, title: str, subtitle: str) -> None:
    """Add a left-aligned title, a subtitle and the data source note."""
    fig.text(0.01, 0.98, title, fontsize=13, fontweight="bold", va="top")
    fig.text(0.01, 0.925, subtitle, fontsize=9.5, color=TEXT_SECONDARY, va="top")
    fig.text(0.01, 0.01, SOURCE_NOTE, fontsize=7.5, color=TEXT_SECONDARY, va="bottom")


def plot_daily_time_series(df: pd.DataFrame) -> plt.Figure:
    """Daily mean CO over the whole period, with the valid hours behind each mean."""
    daily = daily_co_summary(df)

    fig, (ax_co, ax_hours) = plt.subplots(
        2, 1, figsize=(11, 6.2), sharex=True, gridspec_kw={"height_ratios": [3, 1]}
    )
    ax_co.plot(daily.index, daily["mean_co"], color=SINGLE_SERIES_COLOR, linewidth=1.5)
    ax_co.set_ylabel(CO_AXIS_LABEL)
    ax_co.set_ylim(bottom=0)
    _style_axes(ax_co)

    ax_hours.bar(daily.index, daily["valid_hours"], width=1.0, color=TEXT_SECONDARY)
    ax_hours.set_ylabel("Valid hours")
    ax_hours.set_ylim(0, 24)
    ax_hours.set_yticks([0, 12, 24])
    _style_axes(ax_hours)

    _add_titles(
        fig,
        "Daily mean CO concentration, March 2004 to April 2005",
        "Top: mean of the valid hourly values of each day (gaps = no valid hour). "
        "Bottom: number of valid hourly values behind each daily mean.",
    )
    fig.subplots_adjust(left=0.07, right=0.98, top=0.86, bottom=0.1, hspace=0.12)
    return fig


def plot_hourly_distribution(df: pd.DataFrame) -> plt.Figure:
    """Histogram of all valid hourly CO values, with mean and median marked."""
    values = df[CO_COLUMN].dropna()
    mean, median = values.mean(), values.median()

    # Values are recorded with one decimal (0.1, 0.2, ...). Bin edges halfway
    # between those values give every bin exactly two possible values, which
    # avoids a saw-tooth pattern created by the binning rather than the data.
    bin_edges = np.arange(0.05, values.max() + 0.25, 0.2)

    fig, ax = plt.subplots(figsize=(9, 5.4))
    ax.hist(values, bins=bin_edges, color=SINGLE_SERIES_COLOR,
            edgecolor="white", linewidth=0.6)
    label_height = ax.get_ylim()[1] * 0.97
    for value, name, style, align in [
        (median, "Median", "--", "right"),
        (mean, "Mean", ":", "left"),
    ]:
        ax.axvline(value, color="#191919", linestyle=style, linewidth=1.5)
        padded = f" {name} {value:.2f} "
        ax.text(value, label_height, padded, fontsize=9, va="top", ha=align)
    ax.set_xlabel(CO_AXIS_LABEL)
    ax.set_ylabel("Number of hours")
    _style_axes(ax)

    _add_titles(
        fig,
        "Distribution of hourly CO concentrations",
        f"All {len(values):,} valid hourly values, bins of 0.2 mg/m³.",
    )
    fig.subplots_adjust(left=0.1, right=0.97, top=0.84, bottom=0.15)
    return fig


def plot_daily_mean_by_day_type(df: pd.DataFrame) -> plt.Figure:
    """Box plot of daily mean CO for weekdays and weekends, with every day shown."""
    daily = daily_co_summary(df).dropna(subset=["mean_co"])
    groups = [daily.loc[daily["day_type"] == name, "mean_co"] for name in DAY_TYPE_ORDER]

    fig, ax = plt.subplots(figsize=(8, 5.6))
    ax.boxplot(
        groups,
        positions=[1, 2],
        widths=0.45,
        showfliers=False,  # every day is drawn as a point below, outliers included
        medianprops={"color": "#191919", "linewidth": 1.8},
        boxprops={"color": TEXT_SECONDARY},
        whiskerprops={"color": TEXT_SECONDARY},
        capprops={"color": TEXT_SECONDARY},
    )
    for position, (name, values) in enumerate(zip(DAY_TYPE_ORDER, groups), start=1):
        offsets = ((values.reset_index(drop=True).index % 9) - 4) * 0.025
        ax.scatter(position + offsets, values, s=14, alpha=0.6,
                   color=DAY_TYPE_COLORS[name], marker=DAY_TYPE_MARKERS[name],
                   linewidths=0)

    ax.set_xticks([1, 2], [f"{name}\n(n = {len(values)} days)"
                           for name, values in zip(DAY_TYPE_ORDER, groups)])
    ax.set_ylabel("Daily mean CO (mg/m³)")
    ax.set_ylim(bottom=0)
    _style_axes(ax)

    _add_titles(
        fig,
        "Daily mean CO on weekdays and weekends",
        "Exploratory: every day with at least one valid hour; no minimum-hours rule yet.\n"
        "Weekend = Saturday and Sunday; holidays not treated separately. "
        "Box: quartiles; whiskers: 1.5 IQR.",
    )
    fig.subplots_adjust(left=0.12, right=0.97, top=0.8, bottom=0.17)
    return fig


def plot_diurnal_profile(df: pd.DataFrame) -> plt.Figure:
    """Mean CO for each hour of the day, separately for weekdays and weekends."""
    hours = df["datetime"].dt.hour
    day_type = label_day_type(df["datetime"])

    fig, ax = plt.subplots(figsize=(10, 5.6))
    for name in DAY_TYPE_ORDER:
        subset = df.loc[day_type == name, CO_COLUMN]
        profile = subset.groupby(hours[day_type == name]).mean()
        ax.plot(profile.index, profile.values, label=name,
                color=DAY_TYPE_COLORS[name], linestyle=DAY_TYPE_LINESTYLES[name],
                marker=DAY_TYPE_MARKERS[name], markersize=5, linewidth=2)

    ax.set_xticks(range(0, 24, 2))
    ax.set_xlim(-0.5, 23.5)
    ax.set_xlabel("Hour of day (as recorded)")
    ax.set_ylabel("Mean CO (mg/m³)")
    ax.set_ylim(bottom=0)
    ax.legend(frameon=False, loc="upper left", fontsize=9)
    _style_axes(ax)

    _add_titles(
        fig,
        "Average daily cycle of CO on weekdays and weekends",
        "Mean of all valid hourly values recorded at each hour. "
        "Hour labels may be shifted by one hour during summer time.",
    )
    fig.subplots_adjust(left=0.08, right=0.97, top=0.84, bottom=0.15)
    return fig


FIGURES = {
    "01_co_daily_time_series.png": plot_daily_time_series,
    "02_co_hourly_distribution.png": plot_hourly_distribution,
    "03_co_daily_mean_by_day_type.png": plot_daily_mean_by_day_type,
    "04_co_diurnal_profile.png": plot_diurnal_profile,
}


def main() -> None:
    df = load_processed(PROCESSED_CSV_PATH)
    FIGURES_DIR.mkdir(exist_ok=True)

    for filename, make_figure in FIGURES.items():
        fig = make_figure(df)
        fig.savefig(FIGURES_DIR / filename, dpi=150)
        plt.close(fig)
        print(f"Saved figures/{filename}")


if __name__ == "__main__":
    main()
