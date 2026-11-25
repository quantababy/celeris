
import pandas as pd

from app.pipeline.features.lags import (
    LagFeatures,
)


def fixture():

    return pd.DataFrame({
        "Date": pd.date_range(
            "2025-01-01",
            periods=12,
            freq="MS",
        ),

        "SKU_ID": ["A"] * 12,
        "Region": ["India"] * 12,

        "history_demand": [
            10 * i
            for i in range(1, 13)
        ],
    })


def test_latest_available_lag():

    result = LagFeatures().transform(
        fixture()
    )

    assert result.iloc[-1]["lag_1"] == 120


def test_three_month_lag():

    result = LagFeatures().transform(
        fixture()
    )

    assert result.iloc[-1]["lag_3"] == 100


def test_annual_window_lag():

    result = LagFeatures().transform(
        fixture()
    )

    assert result.iloc[-1]["lag_12"] == 10


def test_publication_delay():

    result = LagFeatures(
        publication_delay_months=1
    ).transform(fixture())

    assert result.iloc[-1]["lag_1"] == 110


def test_missing_lag_preserved():

    df = fixture()

    df.loc[10, "history_demand"] = None

    result = LagFeatures().transform(df)

    assert pd.isna(
        result.iloc[-1]["lag_2"]
    )

    assert result.iloc[-1][
        "lag_2_available"
    ] == 0


def test_no_cross_series_leakage():

    first = fixture()

    second = fixture()

    second["SKU_ID"] = "B"

    second["history_demand"] = 500

    result = LagFeatures().transform(
        pd.concat(
            [first, second],
            ignore_index=True,
        )
    )

    first_b = result[
        result["SKU_ID"].eq("B")
    ].iloc[0]

    assert first_b["lag_1"] == 500

    assert pd.isna(
        first_b["lag_2"]
    )
