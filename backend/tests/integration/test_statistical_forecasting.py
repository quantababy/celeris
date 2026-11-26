
import numpy as np
import pandas as pd

from app.pipeline.forecasting.statistical import (
    StatisticalForecastEngine,
    MODELS,
)


def history():

    dates = pd.date_range(
        "2019-01-01",
        periods=94,
        freq="MS",
    )

    return pd.concat([

        pd.DataFrame({
            "Date": dates,

            "SKU_ID": sku,

            "Region": "India",

            "Demand_Unconstrained": values,

            "demand_method": "observed_proxy",

            "row_status": "observed",
        })

        for sku, values in [

            ("A", np.arange(94) + 100),

            ("B", np.resize(
                [0, 0, 90],
                94,
            )),

            ("ZERO", np.zeros(94)),

        ]

    ], ignore_index=True)


def keys():

    return pd.DataFrame([

        {
            "Origin": pd.Timestamp(
                "2026-10-01"
            ),

            "Target_Date": target,

            "SKU_ID": sku,

            "Region": "India",

            "Horizon": horizon,
        }

        for sku in ["A", "B", "ZERO"]

        for horizon, target in enumerate(

            pd.date_range(
                "2026-11-01",
                periods=19,
                freq="MS",
            ),

            start=1,
        )

    ])


def test_complete_statistical_engine():

    result = StatisticalForecastEngine().predict(
        history(),
        keys(),
    )

    assert len(result) == (
        57 * len(MODELS)
    )

    assert result.loc[
        result["Model"].eq("naive"),
        "Prediction",
    ].notna().all()

    assert result.loc[
        result["Prediction"].isna(),
        "Method",
    ].eq("unavailable").all()


def test_nonnegative_forecasts():

    result = StatisticalForecastEngine().predict(
        history(),
        keys(),
    )

    assert result[
        "Prediction"
    ].ge(0).all()


def test_naive_predictions():

    result = StatisticalForecastEngine().predict(
        history(),
        keys(),
    )

    rows = result.loc[
        result["SKU_ID"].eq("A")
        & result["Model"].eq("naive")
    ]

    assert rows[
        "Prediction"
    ].eq(193).all()


def test_zero_series_predictions():

    result = StatisticalForecastEngine().predict(
        history(),
        keys(),
    )

    rows = result.loc[
        result["SKU_ID"].eq("ZERO")
        & result["Model"].ne("seasonal_trend")
    ]

    assert rows[
        "Prediction"
    ].eq(0).all()


def test_future_observation_invariance():

    engine = StatisticalForecastEngine()

    source = history()

    future = source.iloc[:1].copy()

    future["Date"] = pd.Timestamp(
        "2026-11-01"
    )

    future[
        "Demand_Unconstrained"
    ] = 999999

    modified = pd.concat(
        [source, future],
        ignore_index=True,
    )

    first = engine.predict(
        source,
        keys(),
    )

    second = engine.predict(
        modified,
        keys(),
    )

    pd.testing.assert_frame_equal(
        first,
        second,
    )


def test_unknown_sku_not_fabricated():

    requested = keys().iloc[:19].copy()

    requested["SKU_ID"] = "NEW"

    result = StatisticalForecastEngine().predict(
        history(),
        requested,
    )

    assert result[
        "Prediction"
    ].isna().all()

    assert result[
        "Method"
    ].eq("unavailable").all()


def test_explicit_fallback():

    requested = keys().iloc[:19].copy()

    source = history()

    source = source.loc[
        source["SKU_ID"].eq("A")
    ].tail(3)

    result = StatisticalForecastEngine().predict(
        source,
        requested,
        allow_fallback=True,
    )

    seasonal = result.loc[
        result["Model"].eq("seasonal_naive")
    ].reset_index(drop=True)

    assert len(seasonal) == 19

    expected_methods = [
        "fallback_historical_mean"
    ] * 19

    expected_methods[9:12] = [
        "seasonal_naive"
    ] * 3

    assert seasonal["Method"].tolist() == expected_methods

    assert (
        seasonal["Method"]
        .eq("fallback_historical_mean")
        .sum()
        == 16
    )

    assert (
        seasonal["Method"]
        .eq("seasonal_naive")
        .sum()
        == 3
    )


def test_publication_delay():

    result = StatisticalForecastEngine(
        publication_delay_months=1
    ).predict(
        history(),
        keys(),
    )

    rows = result.loc[
        result["SKU_ID"].eq("A")
        & result["Model"].eq("naive")
    ]

    assert rows[
        "Prediction"
    ].eq(192).all()
