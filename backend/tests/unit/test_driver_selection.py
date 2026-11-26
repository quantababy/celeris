
import pandas as pd
import pytest

from app.pipeline.drivers.selection import (
    DriverSelector,
)


def fixture():

    return pd.DataFrame({
        "Origin": pd.to_datetime(
            ["2026-10-01"] * 5
        ),

        "Indicator": [
            "industrial",
            "industrial",
            "exchange",
            "inflation",
            "commodity",
        ],

        "Lag": [2, 3, 1, 4, 6],

        "Correlation": [
            0.85, 0.70, -0.75, 0.90, 0.10
        ],

        "Absolute_Correlation": [
            0.85, 0.70, 0.75, 0.90, 0.10
        ],

        "Adjusted_P_Value": [
            0.01, 0.02, 0.03, 0.20, 0.01
        ],

        "Pairs": [80] * 5,
    })


def test_best_lag_selected():

    result = DriverSelector().select(
        fixture()
    )

    industrial = result.loc[
        result["Indicator"].eq(
            "industrial"
        )
    ]

    assert industrial["Lag"].tolist() == [
        2
    ]


def test_negative_driver_preserved():

    result = DriverSelector().select(
        fixture()
    )

    exchange = result.loc[
        result["Indicator"].eq(
            "exchange"
        )
    ]

    assert exchange.iloc[0][
        "Correlation"
    ] == -0.75


def test_insignificant_driver_excluded():

    result = DriverSelector().select(
        fixture()
    )

    assert "inflation" not in (
        result["Indicator"].tolist()
    )


def test_weak_driver_excluded():

    result = DriverSelector().select(
        fixture()
    )

    assert "commodity" not in (
        result["Indicator"].tolist()
    )


def test_maximum_driver_count():

    result = DriverSelector(
        maximum_drivers=1
    ).select(fixture())

    assert len(result) == 1

    assert result.iloc[0][
        "Indicator"
    ] == "industrial"


def test_mixed_origins_rejected():

    source = fixture()

    source.loc[
        0, "Origin"
    ] = pd.Timestamp(
        "2026-09-01"
    )

    with pytest.raises(ValueError):

        DriverSelector().select(
            source
        )
