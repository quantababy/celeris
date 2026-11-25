
import pandas as pd

from app.pipeline.ingestion.profiler import (
    DataProfiler,
)


def test_basic_profile():

    df = pd.DataFrame({
        "SKU_ID": ["A", "B", "C"],
        "Units_Sold": ["10", "20", "30"],
    })

    result = DataProfiler().profile(
        df,
        "sample.csv",
    )

    assert result["rows"] == 3
    assert result["columns"] == 2
    assert result["missing_cells"] == 0


def test_missing_values():

    df = pd.DataFrame({
        "value": ["10", "", "NULL", "20"],
    })

    result = DataProfiler().profile(
        df,
        "sample.csv",
    )

    assert result["missing_cells"] == 2
    assert result["missing_pct"] == 50.0


def test_exact_duplicates():

    df = pd.DataFrame({
        "SKU_ID": ["A", "A", "B"],
        "Units_Sold": ["10", "10", "20"],
    })

    result = DataProfiler().profile(
        df,
        "sample.csv",
    )

    assert result["exact_duplicate_rows"] == 1


def test_duplicate_keys():

    df = pd.DataFrame({
        "SKU_ID": ["A", "A", "B"],
        "Region": ["India", "India", "India"],
        "Units_Sold": ["10", "20", "30"],
    })

    result = DataProfiler().profile(
        df,
        "sample.csv",
        primary_key=("SKU_ID", "Region"),
    )

    assert result["duplicate_key_rows"] == 1
    assert result["exact_duplicate_rows"] == 0


def test_numeric_statistics():

    series = pd.Series(
        ["0", "10", "20", "-5"],
        name="Units_Sold",
    )

    result = DataProfiler().profile_column(series)

    assert result["inferred_dtype"] == "integer"

    stats = result["numeric_statistics"]

    assert stats["min"] == -5
    assert stats["max"] == 20
    assert stats["negative_count"] == 1
    assert stats["zero_count"] == 1


def test_date_formats():

    series = pd.Series(
        [
            "2026-10",
            "2026/10",
            "2026-10-01",
            "Oct-26",
        ],
        name="Date",
    )

    result = DataProfiler().profile_column(series)

    assert result["date_formats"]["YYYY-MM"] == 1
    assert result["date_formats"]["YYYY/MM"] == 1
    assert result["date_formats"]["MMM-YY"] == 1


def test_empty_dataframe():

    df = pd.DataFrame(columns=["SKU_ID"])

    result = DataProfiler().profile(
        df,
        "empty.csv",
    )

    assert result["rows"] == 0
    assert result["missing_pct"] == 0.0


def test_raw_values_unchanged():

    df = pd.DataFrame({
        "SKU_ID": ["0001", "0002"],
        "Units_Sold": ["NULL", "1,000"],
    })

    original = df.copy(deep=True)

    DataProfiler().profile(df, "sample.csv")

    pd.testing.assert_frame_equal(
        df,
        original,
    )
