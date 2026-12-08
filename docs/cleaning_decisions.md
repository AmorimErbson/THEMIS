# Cleaning Decisions

This document records every decision that changes how the raw Air Quality data are turned into the processed dataset. Evidence comes from inspecting `data/raw/AirQualityUCI.csv` (SHA-256 `13277ae5…f996`, see `data/SOURCE.md`) with every field read as text, before any conversion.

**Status:** all decisions below are implemented in `src/cleaning.py`. Running `python -m src.cleaning` produces `data/processed/air_quality_clean.csv` with 9,357 rows and 14 columns. The counts under "Impact on the dataset" were first measured on the raw file and then confirmed on the processed file: the missing-value counts per column, the 31 rows with every measurement missing, the 13 negative temperatures and the 7,674 valid `CO(GT)` hours all match. The raw CSV's SHA-256 is unchanged after cleaning.

The processed file uses standard CSV conventions: `,` between fields, `.` as the decimal mark, ISO 8601 timestamps (`2004-03-10 18:00:00`) and empty fields for missing values.

---

### Decision: Use the CSV file as the raw source

- Problem identified: The UCI archive contains the same dataset in two formats, `AirQualityUCI.csv` and `AirQualityUCI.xlsx`.
- Evidence: The CSV can be read with pandas alone. Reading the XLSX requires `openpyxl`, which is not among the project's allowed dependencies. The two files were not compared cell by cell, for the same reason.
- Decision: Read only `AirQualityUCI.csv`. The XLSX is kept in `data/raw/` untouched.
- Rationale: Avoids an extra dependency. The CSV holds the 15 documented variables.
- Impact on the dataset: None on the values. It is not verified that the CSV and XLSX are identical.

### Decision: Parse the non-standard CSV format explicitly

- Problem identified: The file does not follow common CSV conventions.
- Evidence: Fields are separated by `;` (16 per line on all 9,472 lines). Decimals use a comma (`2,6`). Dates are `DD/MM/YYYY`; times are `HH.MM.SS` with dots. The file is plain ASCII with CRLF line endings and no byte order mark.
- Decision: Read with `sep=";"` and `decimal=","`, and parse dates and times with the explicit format `%d/%m/%Y %H.%M.%S`.
- Rationale: Default settings would read the whole line as one column, or numbers like `2,6` as text. An explicit date format avoids pandas guessing day-first versus month-first.
- Impact on the dataset: None on the values. It makes them readable as numbers and timestamps.

### Decision: Remove empty format artifacts

- Problem identified: The file contains columns and rows that hold no data.
- Evidence: Every line ends with `;;`, which produces 2 extra unnamed columns that are empty on all 9,357 data rows. The file also ends with 114 rows made only of separators, with no date, time or value.
- Decision: Drop the 2 unnamed empty columns and the 114 fully empty rows.
- Rationale: They are artifacts of how the file was exported, not observations.
- Impact on the dataset: 17 columns become 15, and 9,471 read rows become 9,357. No measurement is lost.

### Decision: Keep rows where every measurement is missing

- Problem identified: Some rows have a valid date and time but no measurement at all.
- Evidence: 31 rows have the missing-value code in all 13 measurement columns.
- Decision: Keep these rows, with their measurements set to missing.
- Rationale: With them, the dataset is a complete hourly sequence (9,357 consecutive hours, no gaps), and missing data stays explicit rather than hidden as absent rows.
- Impact on the dataset: No rows removed. These rows contribute nothing to any average.

### Decision: Convert the -200 code to missing values

- Problem identified: The dataset page states that missing values are tagged with `-200`.
- Evidence: The code appears in two spellings: `-200` and `-200,0`. In `CO(GT)` there are 1,592 + 91 = 1,683 occurrences. `C6H6(GT)` uses only `-200,0` (366). No other value starts with `-200`.
- Decision: After converting the 13 measurement columns to numbers, replace every value equal to -200 with a missing value (`NaN`).
- Rationale: Comparing numbers instead of text catches both spellings. Leaving -200 in place would pull every average far below the real values.
- Impact on the dataset: Values set to missing per column: CO(GT) 1,683; PT08.S1(CO) 366; NMHC(GT) 8,443; C6H6(GT) 366; PT08.S2(NMHC) 366; NOx(GT) 1,639; PT08.S3(NOx) 366; NO2(GT) 1,642; PT08.S4(NO2) 366; PT08.S5(O3) 366; T 366; RH 366; AH 366.

### Decision: Keep negative temperatures

- Problem identified: The temperature column `T` contains negative values other than -200.
- Evidence: 13 values, such as `-0,3` and `-0,6` (°C).
- Decision: Keep them as valid measurements.
- Rationale: Temperatures slightly below 0 °C are plausible in winter. They are not the missing-value code.
- Impact on the dataset: None.

### Decision: Combine Date and Time into one timestamp

- Problem identified: Date and time are stored as two separate text columns.
- Evidence: All 9,357 rows match `DD/MM/YYYY` and `HH.MM.SS`. Times are always on the hour (24 distinct values). Parsed timestamps run from 2004-03-10 18:00 to 2005-04-04 14:00, sorted ascending, with no duplicates and a step of exactly one hour between consecutive rows.
- Decision: Build a single `datetime` column from `Date` and `Time`, then drop the two original text columns.
- Rationale: A real timestamp type is needed for daily aggregation and for identifying the day of the week. Keeping the text columns would duplicate the same information.
- Impact on the dataset: 15 columns become 14. No rows change.

### Decision: Treat timestamps as local time without a time zone

- Problem identified: The source does not state whether times are local time (with daylight saving changes) or a fixed offset.
- Evidence: The recording period includes three daylight saving changes in Italy (2004-03-28, 2004-10-31 and 2005-03-27). In local clock time, each would leave one hour missing or repeated. The file has neither: the hourly sequence is perfectly regular.
- Decision: Keep the timestamps as they are, without attaching a time zone, and do not shift any hour.
- Rationale: Any correction would rest on an assumption the data cannot confirm.
- Impact on the dataset: None on the values. Hour-of-day labels may be off by one hour for part of the year; this is recorded as a limitation.

### Decision: Keep NMHC(GT) and flag its missing data

- Problem identified: `NMHC(GT)` is mostly missing.
- Evidence: 8,443 of 9,357 values (90.2%) are missing.
- Decision: Keep the column in the processed dataset and report its missing share in the missing-data summary. No automatic threshold is used to drop columns.
- Rationale: The variable is not part of the research question, so it does not affect the analysis. Keeping it preserves information for future work, and dropping columns by a threshold would need a justified threshold.
- Impact on the dataset: None.

### Decision: Use CO(GT) as the analysis variable

- Problem identified: Two columns relate to carbon monoxide.
- Evidence: `CO(GT)` is the hourly concentration measured by the certified reference analyzer, in mg/m³ (7,674 valid hours, 82.0%). `PT08.S1(CO)` is the raw response of a tin oxide sensor, with no physical unit (8,991 valid hours, 96.1%). The dataset page reports cross-sensitivities and sensor drift.
- Decision: Use `CO(GT)` to answer the research question. `PT08.S1(CO)` stays in the processed dataset.
- Rationale: The question asks about CO concentration, which `CO(GT)` measures in physical units. Sensor drift could create or hide differences that are not about CO.
- Impact on the dataset: None on the processed file. The analysis uses 7,674 hourly CO values before any daily aggregation rule is applied.
