
import pandas as pd
import pytest

from app.pipeline.drivers.macro import (
    MacroTransformer,
    transform_series,
)


def test_monthly_difference():

    result = transform_series(
        pd.Series([100, 110, 125]),
        "diff_1",
    )

    assert result.iloc[-1] == 15


def test_monthly_growth():

    result = transform_series(
        pd.Series([100, 120]),
        "pct_1",
    )

    assert result.iloc[-1] == pytest.approx(0.20)


def test_annual_difference():

    result = transform_series(
        pd.Series(range(13)),
        "diff_12",
    )

    assert result.iloc[-1] == 12


def test_zero_denominator():

    result = transform_series(
        pd.Series([0, 100]),
        "pct_1",
    )

    assert pd.isna(result.iloc[-1])


def test_missing_month_preserved():

    snapshot = pd.DataFrame({
        "Date": pd.to_datetime([
            "2026-01-01",
            "2026-03-01",
        ]),
        "Indicator": ["industrial"] * 2,
        "Value": [100, 120],
    })

    result = MacroTransformer().transform(
        snapshot
    )

    assert len(result) == 3

    assert pd.isna(
        result.loc[
            "2026-02-01",
            "industrial__level",
        ]
    )

    assert pd.isna(
        result.loc[
            "2026-03-01",
            "industrial__diff_1",
        ]
    )


def test_multiple_vintages_rejected():

    snapshot = pd.DataFrame({
        "Date": pd.to_datetime([
            "2026-01-01",
            "2026-01-01",
        ]),
        "Indicator": ["industrial"] * 2,
        "Value": [100, 120],
    })

    with pytest.raises(ValueError):

        MacroTransformer().transform(
            snapshot
        )


def test_invalid_transformation():

    with pytest.raises(ValueError):

        transform_series(
            pd.Series([100, 120]),
            "unknown",
        )
