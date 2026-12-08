"""Tests for the cleaning functions, using small hand-made inputs.

Run from the project root:
    python -m pytest
"""

import numpy as np
import pandas as pd
import pytest

from src.cleaning import (
    combine_date_time,
    drop_empty_artifacts,
    load_raw_csv,
    replace_missing_code,
)


def test_missing_code_becomes_nan_in_both_spellings(tmp_path):
    """-200 and -200,0 in the raw file must both end up as NaN.

    The raw file writes the missing-value code in two ways. Reading the
    file turns both into the number -200.0, and replace_missing_code must
    then replace it only in the measurement columns given to it.
    """
    raw_file = tmp_path / "sample.csv"
    raw_file.write_text(
        "Date;Time;CO(GT);C6H6(GT);T;;\n"
        "10/03/2004;18.00.00;2,6;-200,0;-200;;\n"
        "10/03/2004;19.00.00;-200;11,9;-0,3;;\n",
        encoding="ascii",
    )
    raw = load_raw_csv(raw_file)

    result = replace_missing_code(raw, columns=["CO(GT)", "C6H6(GT)"])

    assert np.isnan(result.loc[1, "CO(GT)"])      # written as -200
    assert np.isnan(result.loc[0, "C6H6(GT)"])    # written as -200,0
    assert result.loc[0, "CO(GT)"] == pytest.approx(2.6)
    assert result.loc[1, "T"] == pytest.approx(-0.3)  # real negative value kept
    assert result.loc[0, "T"] == -200            # column not listed: untouched
    assert raw.loc[1, "CO(GT)"] == -200          # input DataFrame not modified


def test_combine_date_time_reads_day_first_and_dotted_time():
    """Date and Time must become one timestamp, read as day/month/year."""
    df = pd.DataFrame(
        {
            "Date": ["03/04/2004", "13/04/2004"],
            "Time": ["18.00.00", "07.00.00"],
            "CO(GT)": [2.6, 1.0],
        }
    )

    result = combine_date_time(df)

    assert list(result.columns) == ["datetime", "CO(GT)"]
    assert result.loc[0, "datetime"] == pd.Timestamp("2004-04-03 18:00:00")  # 3 April
    assert result.loc[1, "datetime"] == pd.Timestamp("2004-04-13 07:00:00")

    with pytest.raises(ValueError):
        combine_date_time(df.assign(Time=["18:00:00", "07:00:00"]))


def test_drop_empty_artifacts_keeps_rows_that_only_have_a_timestamp():
    """Fully empty rows and columns go; a row with only Date and Time stays."""
    df = pd.DataFrame(
        {
            "Date": ["10/03/2004", "10/03/2004", np.nan],
            "Time": ["18.00.00", "19.00.00", np.nan],
            "CO(GT)": [2.6, np.nan, np.nan],
            "Unnamed: 15": [np.nan, np.nan, np.nan],
        }
    )

    result = drop_empty_artifacts(df)

    assert list(result.columns) == ["Date", "Time", "CO(GT)"]
    assert len(result) == 2
    assert result.iloc[1]["Time"] == "19.00.00"  # no measurement, still kept
    assert df.shape == (3, 4)                    # input DataFrame not modified
