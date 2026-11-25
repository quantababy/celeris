
import pandas as pd
import pytest

from app.pipeline.features.rolling import (
    RollingFeatures,
)


def fixture(values=None):

    if values is None:

        values = [
            10 * i
            for i in range(1, 13)
        ]

    return pd.DataFrame({
        "Date": pd.date_range(
            "2025-01-01",
            periods=len(values),
            freq="MS",
        ),

        "SKU_ID": ["A"] * len(values),
        "Region": ["India"] * len(values),

        "history_demand": values,
    })


def test_rolling_mean():

    result = RollingFeatures().transform(
        fixture()
    )

    assert result.iloc[-1][
        "rolling_3_mean"
    ] == 110


def test_rolling_median():

    result = RollingFeatures().transform(
        fixture()
    )

    assert result.iloc[-1][
        "rolling_3_median"
    ] == 110


def test_linear_trend():

    result = RollingFeatures().transform(
        fixture()
    )

    assert result.iloc[-1][
        "rolling_12_trend"
    ] == pytest.approx(10)


def test_insufficient_coverage():

    df = fixture()

    df.loc[10, "history_demand"] = None

    result = RollingFeatures().transform(df)

    assert pd.isna(
        result.iloc[-1]["rolling_3_mean"]
    )


def test_rolling_zero_rate():

    result = RollingFeatures().transform(
        fixture([100, 0, 100, 0, 100, 0])
    )

    assert result.iloc[-1][
        "rolling_6_zero_rate"
    ] == pytest.approx(0.5)


def test_zero_mean_cv():

    result = RollingFeatures().transform(
        fixture([0] * 12)
    )

    assert pd.isna(
        result.iloc[-1]["rolling_12_cv"]
    )


def test_publication_delay():

    result = RollingFeatures(
        publication_delay_months=1
    ).transform(fixture())

    assert result.iloc[-1][
        "rolling_3_mean"
    ] == 100


def test_trend_preserves_calendar_spacing():

    result = RollingFeatures.slope(
        [10, float("nan"), 30]
    )

    assert result == pytest.approx(10)
