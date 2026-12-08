"""Figures for the CO weekday/weekend study.

Reads the processed dataset and saves PNG figures to figures/. Nothing here
modifies the data. Day aggregation and day selection come from
src/analysis.py, so the figures show exactly the days used in the
statistical analysis, except figures 1 and 2, which describe all the data.

Usage (from the project root):
    python -m src.plots
"""

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from src.analysis import (
    CO_COLUMN,
    MIN_VALID_HOURS,
    aggregate_daily,
    classify_days,
    select_analysis_days,
)
from src.cleaning import PROJECT_ROOT, load_processed

FIGURES_DIR = PROJECT_ROOT / "figures"

CO_AXIS_LABEL = "CO concentration (mg/m³)"
DAY_SELECTION_NOTE = (
    f"Days with at least {MIN_VALID_HOURS} valid hours; public holidays on weekdays "
    "excluded. Weekend = Saturday and Sunday."
)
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


def analysis_days(df: pd.DataFrame) -> pd.DataFrame:
    """The days used in the statistical analysis, with their daily means."""
    return select_analysis_days(classify_days(aggregate_daily(df)))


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
    daily = aggregate_daily(df)

    fig, (ax_co, ax_hours) = plt.subplots(
        2, 1, figsize=(11, 6.2), sharex=True, gridspec_kw={"height_ratios": [3, 1]}
    )
    ax_co.plot(daily.index, daily["daily_mean"], color=SINGLE_SERIES_COLOR, linewidth=1.5)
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
        ax.text(value, label_height, f" {name} {value:.2f} ",
                fontsize=9, va="top", ha=align)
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
    days = analysis_days(df)
    groups = [days.loc[days["day_type"] == name, "daily_mean"] for name in DAY_TYPE_ORDER]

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
        f"{DAY_SELECTION_NOTE}\nBox: quartiles; whiskers: 1.5 IQR; points: individual days.",
    )
    fig.subplots_adjust(left=0.12, right=0.97, top=0.8, bottom=0.17)
    return fig


def plot_diurnal_profile(df: pd.DataFrame) -> plt.Figure:
    """Mean CO for each hour of the day, separately for weekdays and weekends.

    Uses the hourly values of the days kept in the statistical analysis.
    """
    day_type_by_date = analysis_days(df)["day_type"]
    dates = df["datetime"].dt.normalize()
    hourly = df.assign(day_type=dates.map(day_type_by_date)).dropna(subset=["day_type"])

    fig, ax = plt.subplots(figsize=(10, 5.6))
    for name in DAY_TYPE_ORDER:
        group = hourly[hourly["day_type"] == name]
        profile = group.groupby(group["datetime"].dt.hour)[CO_COLUMN].mean()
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
        "Mean of the valid hourly values recorded at each hour, on the days used in the "
        "analysis.\nHour labels may be shifted by one hour during summer time.",
    )
    fig.subplots_adjust(left=0.08, right=0.97, top=0.8, bottom=0.15)
    return fig


def plot_normal_qq(df: pd.DataFrame) -> plt.Figure:
    """Normal Q-Q plot of the daily means, one panel per group.

    Points on the straight line mean the sample quantiles match a normal
    distribution with the sample's own mean and standard deviation.
    """
    days = analysis_days(df)

    fig, axes = plt.subplots(1, 2, figsize=(10, 5.2))
    for ax, name in zip(axes, DAY_TYPE_ORDER):
        values = days.loc[days["day_type"] == name, "daily_mean"]
        (theoretical, ordered), (slope, intercept, _) = stats.probplot(values, dist="norm")
        ax.scatter(theoretical, ordered, s=14, alpha=0.7, linewidths=0,
                   color=DAY_TYPE_COLORS[name], marker=DAY_TYPE_MARKERS[name])
        line_x = np.array([theoretical.min(), theoretical.max()])
        ax.plot(line_x, slope * line_x + intercept, color="#191919", linewidth=1.2)
        ax.set_title(f"{name} (n = {len(values)} days)", fontsize=10, loc="left")
        ax.set_xlabel("Theoretical quantiles of a normal distribution")
        ax.set_ylabel("Daily mean CO (mg/m³)")
        _style_axes(ax)

    _add_titles(
        fig,
        "Normal Q-Q plots of daily mean CO",
        f"{DAY_SELECTION_NOTE}\nLine: normal distribution with each group's mean and "
        "standard deviation.",
    )
    fig.subplots_adjust(left=0.08, right=0.98, top=0.76, bottom=0.16, wspace=0.28)
    return fig


FIGURES = {
    "01_co_daily_time_series.png": plot_daily_time_series,
    "02_co_hourly_distribution.png": plot_hourly_distribution,
    "03_co_daily_mean_by_day_type.png": plot_daily_mean_by_day_type,
    "04_co_diurnal_profile.png": plot_diurnal_profile,
    "05_co_daily_mean_qq.png": plot_normal_qq,
}


def main() -> None:
    # Render to files only, without opening windows. Set here rather than at
    # import time, so that a notebook importing this module can still show
    # the figures inline.
    plt.switch_backend("Agg")

    df = load_processed()
    FIGURES_DIR.mkdir(exist_ok=True)

    for filename, make_figure in FIGURES.items():
        fig = make_figure(df)
        fig.savefig(FIGURES_DIR / filename, dpi=150)
        plt.close(fig)
        print(f"Saved figures/{filename}")


if __name__ == "__main__":
    main()
