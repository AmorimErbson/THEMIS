# Analysis Decisions

This document records the decisions behind the statistical comparison in `src/analysis.py`. The decisions about coverage, holidays, effect size and bootstrap were approved before the weekday/weekend difference was computed. The evidence used for them looked only at data coverage and at the dependence between days, not at the difference in CO levels between groups.

Running `python -m src.analysis` reproduces every number below.

---

### Decision: Compare daily means, not hourly values

- Problem identified: Hourly CO values from the same day are strongly related, so treating 7,674 hours as independent observations would overstate the evidence.
- Evidence: CO follows a daily cycle with peaks around 08:00–09:00 and 19:00 on weekdays (figure 4), so neighbouring hours carry overlapping information.
- Decision: Average the valid `CO(GT)` values of each calendar day and use one value per day.
- Rationale: The daily mean removes the dependence between hours of the same day and matches the question, which is about types of day.
- Impact on the dataset: 391 calendar days, of which 355 have at least one valid `CO(GT)` hour.

### Decision: Require at least 18 valid hours per day

- Problem identified: A daily mean built from a few hours is unreliable and may over-represent one part of the day.
- Evidence: Valid hours per day: 0 h on 36 days, 1–17 h on 41 days, 18–24 h on 314 days. Requiring all 24 hours would keep only 157 days, mostly because the 04:00 value is missing on 142 of the 314 days with at least 18 hours. That gap affects both groups similarly (44% of weekdays, 47% of weekend days).
- Decision: Keep days with at least 18 valid hours (75% of the day). Repeat the test with at least 12 and with 24 hours as a sensitivity analysis.
- Rationale: The 18-hour threshold tolerates the systematic 04:00 gap while keeping most days. The sample barely changes between 12 and 20 hours, so the choice within that range has little influence. A 75% data-capture rule is a common convention in air quality monitoring; its regulatory text could not be accessed during this project, so it is not cited as a source here.
- Impact on the dataset: 77 days removed (36 without data, 41 with 1–17 valid hours).

### Decision: Define the weekend as Saturday and Sunday

- Problem identified: The research question needs a rule for which days are weekend days.
- Evidence: The source gives no information on local working patterns beyond the calendar.
- Decision: Saturday and Sunday are weekend days; Monday to Friday are weekdays.
- Rationale: This is the plain meaning of the question.
- Impact on the dataset: No days removed.

### Decision: Exclude public holidays that fall on weekdays

- Problem identified: A public holiday on a weekday is a weekday on the calendar but usually a day off.
- Evidence: Six Italian national public holidays fell on weekdays during the recording period: 2004-04-12, 2004-06-02, 2004-11-01, 2004-12-08, 2005-01-06 and 2005-03-28. Five of them have at least 18 valid hours (2004-06-02 has one). The city is not named in the source, so its local patron saint's day is unknown and not handled.
- Decision: Remove weekday public holidays from the analysis. Holidays on Saturdays or Sundays stay in the weekend group.
- Rationale: The weekday group then contains working days only, without changing the research question. Counting holidays as weekend days would change the question to "working days versus days off".
- Impact on the dataset: 5 days removed. Final sample: 214 weekdays and 95 weekend days (309 days, built from 7,203 hourly values).

### Decision: Use the Mann-Whitney U test

- Problem identified: The test must suit two independent groups of daily means whose distribution was not known in advance.
- Evidence: Shapiro-Wilk rejects normality in both groups (weekday W = 0.962, p < 0.001; weekend W = 0.939, p < 0.001). The Q-Q plots (figure 5) show both groups skewed to the right, with the upper tail above the normal line. Both groups have a similar spread (interquartile range 0.812 and 0.811 mg/m³) and a similar shape.
- Decision: Compare the groups with the two-sided Mann-Whitney U test (`scipy.stats.mannwhitneyu`, normal approximation with tie and continuity corrections).
- Rationale: The test does not assume normality and is less affected by the long upper tail. Because both groups have a similar shape and spread, a significant result can be read as weekday values tending to be higher than weekend values. The test is not read as a test of equal medians. With samples of this size, a Welch t-test would also be defensible; it was not run, so it does not serve as a second chance to reach a result.
- Impact on the dataset: None.

### Decision: Two-sided test at a significance level of 0.05

- Problem identified: The decision rule for the test must be fixed before seeing the result.
- Evidence: The research question asks whether CO is different, with no expected direction.
- Decision: Two-sided alternative; reject H0 when p < 0.05.
- Rationale: A two-sided test matches the question. 0.05 is the conventional level.
- Impact on the dataset: None.

### Decision: Measure the effect size with Cliff's delta

- Problem identified: A p-value says how surprising the data would be under H0, not how large the difference is.
- Evidence: For two independent samples, Cliff's delta and the rank-biserial correlation are the same quantity (δ = 2U / (n₁·n₂) − 1). The implementation computes δ from all weekday/weekend pairs and checks it against the value derived from U; both give 0.559.
- Decision: Report Cliff's delta, defined as P(weekday > weekend) − P(weekday < weekend) for a randomly chosen pair of days. Describe its magnitude with the thresholds of Romano et al. (2006): below 0.147 negligible, below 0.33 small, below 0.474 medium, otherwise large.
- Rationale: It measures the same thing the Mann-Whitney test examines, needs no normality, and has a direct probability reading. The thresholds are conventions, so the value itself is reported alongside the label.
- Impact on the dataset: None.

### Decision: Weekly block bootstrap for confidence intervals

- Problem identified: Daily means are still related to the days around them, which a bootstrap that resamples single days ignores.
- Evidence: Correlation between daily means on the analysis days: 0.60 at a lag of 1 day, 0.18 at 2 days, 0.07 at 3 days and 0.44 at 7 days. The analysis days fall into 56 calendar weeks.
- Decision: Resample whole calendar weeks (Monday to Sunday) with replacement, 10,000 times, with random seed 42, and take the 2.5th and 97.5th percentiles as a 95% interval. Compute intervals for Cliff's delta (main) and for the difference in medians in mg/m³ (to show the size of the difference in physical units).
- Rationale: Keeping a week's days together preserves the dependence between neighbouring days and keeps each week's weekdays and weekend together. The fixed seed makes the intervals reproducible.
- Impact on the dataset: None. For comparison only, a bootstrap of independent days gave almost the same interval for δ ([0.440, 0.671] against [0.443, 0.670]). A plausible explanation is that within a week, weekday and weekend values move up and down together (for example with the season). That shared variation increases the uncertainty of each group but cancels in their difference, offsetting the effect of dependence within each group. The weekly blocks do not capture dependence across weeks (correlation 0.44 at 7 days), which remains a limitation.

---

## Recorded results

Output of `python -m src.analysis` on the processed dataset described in `docs/cleaning_decisions.md`:

| Quantity | Weekday | Weekend |
|---|---:|---:|
| Days | 214 | 95 |
| Hourly values behind the daily means | 4,986 | 2,217 |
| Mean of daily means (mg/m³) | 2.376 | 1.658 |
| Standard deviation (mg/m³) | 0.743 | 0.676 |
| Median (mg/m³) | 2.345 | 1.543 |
| Interquartile range (mg/m³) | 1.919–2.731 | 1.200–2.011 |
| Shapiro-Wilk | W = 0.962, p < 0.001 | W = 0.939, p < 0.001 |

- Mann-Whitney U (weekday sample) = 15,844.5, two-sided p = 4.6 × 10⁻¹⁵.
- Cliff's δ = 0.559 (large), 95% weekly block bootstrap CI [0.443, 0.670].
- Difference in medians (weekday − weekend) = 0.801 mg/m³, 95% weekly block bootstrap CI [0.554, 0.995] mg/m³.

Sensitivity to the minimum number of valid hours (no bootstrap):

| Minimum valid hours | Weekday / weekend days | p-value | Cliff's δ | Median difference (mg/m³) |
|---|---|---:|---:|---:|
| 18 (main) | 214 / 95 | 4.6 × 10⁻¹⁵ | 0.559 | 0.801 |
| 12 | 226 / 96 | 4.0 × 10⁻¹⁵ | 0.553 | 0.808 |
| 24 | 108 / 46 | 3.1 × 10⁻¹⁰ | 0.642 | 0.988 |
