"""Statistical comparison of daily mean CO between weekdays and weekends.

Pipeline:
    1. Aggregate hourly CO(GT) values into daily means.
    2. Label each day as Weekday or Weekend and flag public holidays.
    3. Keep days with enough valid hours; drop public holidays on weekdays.
    4. Describe both groups and check normality (Shapiro-Wilk).
    5. Compare the groups with the Mann-Whitney U test.
    6. Measure the effect size with Cliff's delta.
    7. Estimate confidence intervals with a weekly block bootstrap.

Every analysis decision is documented in docs/analysis_decisions.md.

Usage (from the project root):
    python -m src.analysis
"""

from typing import Callable

import numpy as np
import pandas as pd
from scipy import stats

from src.cleaning import load_processed

CO_COLUMN = "CO(GT)"

MIN_VALID_HOURS = 18
SENSITIVITY_MIN_VALID_HOURS = (12, 24)

ALPHA = 0.05
CONFIDENCE_LEVEL = 0.95
N_BOOTSTRAP = 10_000
RANDOM_SEED = 42

AUTOCORRELATION_LAGS = (1, 2, 3, 7)

# Italian national public holidays inside the recording period
# (2004-03-10 to 2005-04-04). The city of the study is not named in the
# source, so its local patron saint's day cannot be included.
ITALIAN_PUBLIC_HOLIDAYS = pd.to_datetime(
    [
        "2004-04-12",  # Easter Monday
        "2004-04-25",  # Liberation Day
        "2004-05-01",  # Labour Day
        "2004-06-02",  # Republic Day
        "2004-08-15",  # Assumption Day
        "2004-11-01",  # All Saints' Day
        "2004-12-08",  # Immaculate Conception
        "2004-12-25",  # Christmas Day
        "2004-12-26",  # St Stephen's Day
        "2005-01-01",  # New Year's Day
        "2005-01-06",  # Epiphany
        "2005-03-28",  # Easter Monday
    ]
)

# Thresholds for |delta| commonly used to describe Cliff's delta
# (Romano et al., 2006). They are conventions, not laws.
CLIFFS_DELTA_THRESHOLDS = ((0.147, "negligible"), (0.33, "small"), (0.474, "medium"))


# --- Daily aggregation and day selection -------------------------------------


def aggregate_daily(hourly: pd.DataFrame, column: str = CO_COLUMN) -> pd.DataFrame:
    """Average the hourly values of one column per calendar day.

    Args:
        hourly: The processed dataset, with a 'datetime' column.
        column: The measurement to aggregate.

    Returns:
        One row per calendar day, indexed by date, with 'daily_mean' (mean
        of the valid hours, NaN if there are none) and 'valid_hours'.
    """
    by_day = hourly.set_index("datetime")[column].resample("D")
    return pd.DataFrame({"daily_mean": by_day.mean(), "valid_hours": by_day.count()})


def classify_days(
    daily: pd.DataFrame, holidays: pd.DatetimeIndex = ITALIAN_PUBLIC_HOLIDAYS
) -> pd.DataFrame:
    """Add 'day_type' (Weekday/Weekend) and 'is_holiday' to a daily table.

    Saturday and Sunday are weekend days. Holidays are only flagged here;
    whether to drop them is decided by select_analysis_days().
    """
    result = daily.copy()
    is_weekend = result.index.day_of_week >= 5  # Monday is 0, Sunday is 6
    result["day_type"] = np.where(is_weekend, "Weekend", "Weekday")
    result["is_holiday"] = result.index.isin(holidays)
    return result


def select_analysis_days(
    classified: pd.DataFrame, min_valid_hours: int = MIN_VALID_HOURS
) -> pd.DataFrame:
    """Keep the days used in the statistical comparison.

    A day is kept if it has at least `min_valid_hours` valid hourly values
    and is not a public holiday falling on a weekday. Holidays on a Saturday
    or Sunday stay in the weekend group, where they belong anyway.
    """
    enough_hours = classified["valid_hours"] >= min_valid_hours
    weekday_holiday = classified["is_holiday"] & (classified["day_type"] == "Weekday")
    return classified[enough_hours & ~weekday_holiday]


def split_groups(days: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
    """Return the daily means of weekdays and of weekends as two arrays."""
    weekday = days.loc[days["day_type"] == "Weekday", "daily_mean"].to_numpy()
    weekend = days.loc[days["day_type"] == "Weekend", "daily_mean"].to_numpy()
    return weekday, weekend


# --- Description and assumptions ---------------------------------------------


def describe_groups(days: pd.DataFrame) -> pd.DataFrame:
    """Descriptive statistics of the daily means for each group.

    Returns one row per group with the number of days, the number of hourly
    values behind them, and the mean, standard deviation, quartiles and range
    of the daily means (mg/m³).
    """
    grouped = days.groupby("day_type")
    summary = grouped["daily_mean"].describe()
    summary.insert(1, "hourly_values", grouped["valid_hours"].sum())
    summary["iqr"] = summary["75%"] - summary["25%"]
    return summary.rename(columns={"count": "days", "50%": "median"})


def test_normality(days: pd.DataFrame) -> pd.DataFrame:
    """Run the Shapiro-Wilk test on the daily means of each group.

    The null hypothesis of Shapiro-Wilk is that the data come from a normal
    distribution. A small p-value is evidence against normality; a large one
    does not prove normality.
    """
    rows = {}
    for day_type, group in days.groupby("day_type"):
        result = stats.shapiro(group["daily_mean"])
        rows[day_type] = {"W": result.statistic, "p_value": result.pvalue}
    return pd.DataFrame(rows).T


def lag_autocorrelation(
    daily_means: pd.Series, lags: tuple[int, ...] = AUTOCORRELATION_LAGS
) -> pd.Series:
    """Correlation between each day's mean and the mean `lag` calendar days earlier.

    `daily_means` must be indexed by consecutive calendar days, with NaN for
    days that are missing or excluded, so that a lag of 1 always means the
    previous calendar day.
    """
    return pd.Series(
        {lag: daily_means.corr(daily_means.shift(lag)) for lag in lags}, name="r"
    )


# --- Hypothesis test and effect size -----------------------------------------


def mann_whitney(weekday: np.ndarray, weekend: np.ndarray) -> tuple[float, float]:
    """Two-sided Mann-Whitney U test of weekday versus weekend daily means.

    Returns:
        U for the weekday sample (the number of weekday/weekend pairs in
        which the weekday value is larger, ties counted as one half) and
        the two-sided p-value. The normal approximation with tie and
        continuity corrections is used, which suits samples of this size.
    """
    result = stats.mannwhitneyu(
        weekday, weekend, alternative="two-sided", method="asymptotic"
    )
    return float(result.statistic), float(result.pvalue)


def cliffs_delta(group_a: np.ndarray, group_b: np.ndarray) -> float:
    """Cliff's delta: P(a > b) - P(a < b) over all pairs of values.

    Ranges from -1 (every b is larger) to +1 (every a is larger); 0 means
    neither group tends to be larger. For two independent samples it equals
    the rank-biserial correlation, 2U / (n_a * n_b) - 1.
    """
    differences = group_a[:, np.newaxis] - group_b[np.newaxis, :]
    return float(np.sign(differences).mean())


def describe_cliffs_delta(delta: float) -> str:
    """Name the magnitude of Cliff's delta using conventional thresholds."""
    for threshold, label in CLIFFS_DELTA_THRESHOLDS:
        if abs(delta) < threshold:
            return label
    return "large"


def median_difference(group_a: np.ndarray, group_b: np.ndarray) -> float:
    """Median of group_a minus median of group_b, in the data's units."""
    return float(np.median(group_a) - np.median(group_b))


# --- Weekly block bootstrap --------------------------------------------------


def weekly_block_bootstrap(
    days: pd.DataFrame,
    statistic: Callable[[np.ndarray, np.ndarray], float],
    n_resamples: int = N_BOOTSTRAP,
    seed: int = RANDOM_SEED,
) -> np.ndarray:
    """Bootstrap distribution of a two-group statistic, resampling whole weeks.

    The days are grouped into calendar weeks (Monday to Sunday). Each
    resample draws as many weeks as there are, with replacement, keeps every
    day of the drawn weeks, and computes `statistic(weekday, weekend)`.
    Keeping a week's days together preserves the similarity between
    neighbouring days that a day-by-day bootstrap would break.

    Returns:
        An array of `n_resamples` values of the statistic.
    """
    weeks = days.index.to_period("W-SUN")
    blocks = [
        split_groups(week_days) for _, week_days in days.groupby(weeks)
    ]
    rng = np.random.default_rng(seed)

    results = np.empty(n_resamples)
    for i in range(n_resamples):
        drawn = rng.integers(0, len(blocks), size=len(blocks))
        weekday = np.concatenate([blocks[j][0] for j in drawn])
        weekend = np.concatenate([blocks[j][1] for j in drawn])
        results[i] = statistic(weekday, weekend)
    return results


def percentile_interval(
    samples: np.ndarray, confidence: float = CONFIDENCE_LEVEL
) -> tuple[float, float]:
    """Percentile confidence interval from bootstrap samples."""
    tail = (1 - confidence) / 2 * 100
    low, high = np.percentile(samples, [tail, 100 - tail])
    return float(low), float(high)


# --- Full analysis -----------------------------------------------------------


def compare_groups(days: pd.DataFrame, bootstrap: bool = True) -> dict:
    """Run the test, the effect size and (optionally) the bootstrap intervals."""
    weekday, weekend = split_groups(days)
    u_statistic, p_value = mann_whitney(weekday, weekend)
    delta = cliffs_delta(weekday, weekend)

    results = {
        "n_weekday": len(weekday),
        "n_weekend": len(weekend),
        "U": u_statistic,
        "p_value": p_value,
        "cliffs_delta": delta,
        "delta_from_U": 2 * u_statistic / (len(weekday) * len(weekend)) - 1,
        "median_difference": median_difference(weekday, weekend),
    }
    if bootstrap:
        results["delta_ci"] = percentile_interval(
            weekly_block_bootstrap(days, cliffs_delta)
        )
        results["median_difference_ci"] = percentile_interval(
            weekly_block_bootstrap(days, median_difference)
        )
    return results


def main() -> None:
    classified = classify_days(aggregate_daily(load_processed()))
    days = select_analysis_days(classified)

    calendar_days = len(classified)
    no_data = int((classified["valid_hours"] == 0).sum())
    too_few = int(((classified["valid_hours"] > 0)
                   & (classified["valid_hours"] < MIN_VALID_HOURS)).sum())
    holidays_dropped = int(
        (classified["is_holiday"] & (classified["day_type"] == "Weekday")
         & (classified["valid_hours"] >= MIN_VALID_HOURS)).sum()
    )
    print("=== Day selection ===")
    print(f"Calendar days in the data:               {calendar_days}")
    print(f"  without any valid CO(GT) hour:         {no_data}")
    print(f"  with 1 to {MIN_VALID_HOURS - 1} valid hours:            {too_few}")
    print(f"  weekday public holidays (>= {MIN_VALID_HOURS} h):     {holidays_dropped}")
    print(f"Days used in the analysis:               {len(days)}")

    print("\n=== Descriptive statistics of daily mean CO(GT), mg/m³ ===")
    print(describe_groups(days).round(3).T.to_string())

    print("\n=== Normality of daily means (Shapiro-Wilk) ===")
    print(test_normality(days).round(4).to_string())

    print("\n=== Dependence between days (analysis days only) ===")
    calendar_series = days["daily_mean"].reindex(classified.index)
    print(lag_autocorrelation(calendar_series).round(2).to_string())

    results = compare_groups(days)
    print("\n=== Weekday vs weekend: Mann-Whitney U (two-sided) ===")
    print(f"n weekday = {results['n_weekday']}, n weekend = {results['n_weekend']}")
    print(f"U (weekday) = {results['U']:.1f}")
    print(f"p-value     = {results['p_value']:.3g}  (alpha = {ALPHA})")
    print(f"Cliff's delta = {results['cliffs_delta']:.3f} "
          f"({describe_cliffs_delta(results['cliffs_delta'])}); "
          f"check from U: {results['delta_from_U']:.3f}")
    low, high = results["delta_ci"]
    print(f"  {CONFIDENCE_LEVEL:.0%} weekly block bootstrap CI: [{low:.3f}, {high:.3f}]")
    print(f"Median difference (weekday - weekend) = {results['median_difference']:.3f} mg/m³")
    low, high = results["median_difference_ci"]
    print(f"  {CONFIDENCE_LEVEL:.0%} weekly block bootstrap CI: [{low:.3f}, {high:.3f}] mg/m³")
    print(f"Bootstrap: {N_BOOTSTRAP:,} resamples of calendar weeks, seed {RANDOM_SEED}")

    print("\n=== Sensitivity to the minimum number of valid hours (no bootstrap) ===")
    for threshold in (MIN_VALID_HOURS, *SENSITIVITY_MIN_VALID_HOURS):
        alt = compare_groups(select_analysis_days(classified, threshold), bootstrap=False)
        print(f">= {threshold:>2} h: n = {alt['n_weekday']}/{alt['n_weekend']}, "
              f"p = {alt['p_value']:.3g}, delta = {alt['cliffs_delta']:.3f}, "
              f"median difference = {alt['median_difference']:.3f} mg/m³")


if __name__ == "__main__":
    main()
