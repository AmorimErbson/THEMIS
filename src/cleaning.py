"""Clean the raw UCI Air Quality CSV and save the result to data/processed/.

Every decision applied here is documented in docs/cleaning_decisions.md.
The raw file is only read, never written.

Usage (from the project root):
    python -m src.cleaning
"""

from pathlib import Path

import pandas as pd
import numpy as np

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_CSV_PATH = PROJECT_ROOT / "data" / "raw" / "AirQualityUCI.csv"
PROCESSED_CSV_PATH = PROJECT_ROOT / "data" / "processed" / "air_quality_clean.csv"

MISSING_VALUE_CODE = -200

MEASUREMENT_COLUMNS = [
    "CO(GT)",
    "PT08.S1(CO)",
    "NMHC(GT)",
    "C6H6(GT)",
    "PT08.S2(NMHC)",
    "NOx(GT)",
    "PT08.S3(NOx)",
    "NO2(GT)",
    "PT08.S4(NO2)",
    "PT08.S5(O3)",
    "T",
    "RH",
    "AH",
]


def load_raw_csv(path: Path) -> pd.DataFrame:
    """Read the raw Air Quality CSV exactly as stored, without cleaning it.

    The file uses ';' between fields and ',' as the decimal mark. Date and
    Time must stay as text here; they are combined later by
    combine_date_time().

    Args:
        path: Location of AirQualityUCI.csv.

    Returns:
        A DataFrame with all 17 columns of the file, including the two
        unnamed empty ones, and all rows, including the empty trailing rows.
        Measurement columns are numeric; Date and Time are text.
    """
    return pd.read_csv(
        path,
        sep=";",
        decimal=",",
        dtype={"Date": str, "Time": str},
    )


def drop_empty_artifacts(df: pd.DataFrame) -> pd.DataFrame:
    """Remove the columns and rows that contain no data at all.

    A column or row counts as empty only if every one of its cells is
    missing. A row that still has a Date and Time must be kept, even when
    all its measurements are missing.

    Args:
        df: The DataFrame returned by load_raw_csv().

    Returns:
        A new DataFrame without fully empty columns and rows. The input is
        not modified.
    """
    without_empty_rows = df.dropna(axis="index", how="all")
    return without_empty_rows.dropna(axis="columns", how="all")


def replace_missing_code(
    df: pd.DataFrame,
    columns: list[str],
    code: float = MISSING_VALUE_CODE,
) -> pd.DataFrame:
    """Replace the dataset's missing-value code with NaN in the given columns.

    The comparison is numeric, so both spellings found in the raw file
    ('-200' and '-200,0') are caught once the columns are numbers.

    Args:
        df: DataFrame whose measurement columns are already numeric.
        columns: Names of the columns where the code means "missing".
        code: The value that marks a missing measurement.

    Returns:
        A new DataFrame where every value equal to `code` in `columns` is
        NaN. Other columns, and all other values, are unchanged. The input
        is not modified.
    """
    result = df.copy()
    result[columns] = result[columns].replace(code, np.nan)
    return result


def combine_date_time(df: pd.DataFrame) -> pd.DataFrame:
    """Build a single 'datetime' column from the 'Date' and 'Time' text columns.

    Dates are 'DD/MM/YYYY' and times are 'HH.MM.SS' (dots, not colons).
    The format must be given explicitly so that pandas never guesses
    whether the first number is the day or the month.

    Args:
        df: DataFrame with 'Date' and 'Time' text columns.

    Returns:
        A new DataFrame with a 'datetime' column as the first column and
        without 'Date' and 'Time'. The input is not modified.

    Raises:
        ValueError: If any Date/Time pair does not match the expected format.
    """
    result = df.drop(columns=["Date", "Time"])
    timestamps = pd.to_datetime(
        df["Date"] + " " + df["Time"],
        format="%d/%m/%Y %H.%M.%S"
    )
    result.insert(0, "datetime", timestamps)
    return result


def check_hourly_sequence(df: pd.DataFrame) -> None:
    """Verify that the 'datetime' column is a clean hourly time series.

    Checks that there are no missing timestamps, no duplicates, that the
    rows are sorted in ascending order, and that consecutive rows are
    exactly one hour apart.

    Args:
        df: DataFrame with a 'datetime' column.

    Raises:
        ValueError: With a message describing the first problem found.
    """
    timestamps = df["datetime"]

    if timestamps.isna().any():
        raise ValueError("Some rows have no timestamp.")

    duplicates = timestamps.duplicated()
    if duplicates.any():
        raise ValueError(f"Found {duplicates.sum()} duplicated timestamps.")

    if not timestamps.is_monotonic_increasing:
        raise ValueError("Timestamps are not sorted in ascending order.")

    steps = timestamps.diff().dropna()
    irregular_steps = steps[steps != pd.Timedelta(hours=1)]
    if not irregular_steps.empty:
        first_bad = irregular_steps.index[0]
        raise ValueError(
            f"Found {len(irregular_steps)} gaps that are not exactly one hour; "
            f"the first one ends at {timestamps[first_bad]} "
            f"(step of {irregular_steps.iloc[0]})."
        )


def summarize_missing(df: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
    """Count missing values per column, to support data quality decisions.

    The summary only reports; it does not decide which columns to drop.

    Args:
        df: The cleaned DataFrame.
        columns: Names of the columns to summarize.

    Returns:
        A DataFrame with one row per column, indexed by column name, with
        'missing_count' and 'missing_share' (between 0 and 1), sorted from
        the highest to the lowest share.
    """
    missing_count = df[columns].isna().sum()
    summary = pd.DataFrame(
        {
            "missing_count": missing_count,
            "missing_share": missing_count / len(df),
        }
    )
    return summary.sort_values("missing_share", ascending=False)


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    """Apply every cleaning step, in order, to the raw DataFrame.

    Args:
        raw: The DataFrame returned by load_raw_csv().

    Returns:
        The cleaned DataFrame: 'datetime' plus the 13 measurement columns,
        with missing values as NaN.
    """
    without_artifacts = drop_empty_artifacts(raw)
    with_missing_values = replace_missing_code(without_artifacts, MEASUREMENT_COLUMNS)
    return combine_date_time(with_missing_values)


def load_processed(path: Path = PROCESSED_CSV_PATH) -> pd.DataFrame:
    """Read the processed dataset written by main(), restoring the datetime type."""
    return pd.read_csv(path, parse_dates=["datetime"])


def main() -> None:
    raw = load_raw_csv(RAW_CSV_PATH)
    print(f"Read {RAW_CSV_PATH.name}: {raw.shape[0]} rows, {raw.shape[1]} columns")

    cleaned = clean(raw)
    check_hourly_sequence(cleaned)
    print(
        f"Cleaned: {cleaned.shape[0]} rows, {cleaned.shape[1]} columns, "
        f"{cleaned['datetime'].min()} to {cleaned['datetime'].max()}"
    )

    print("\nMissing values per measurement column:")
    print(summarize_missing(cleaned, MEASUREMENT_COLUMNS).to_string())

    PROCESSED_CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    cleaned.to_csv(PROCESSED_CSV_PATH, index=False)
    print(f"\nSaved {PROCESSED_CSV_PATH.relative_to(PROJECT_ROOT)}")


if __name__ == "__main__":
    main()
