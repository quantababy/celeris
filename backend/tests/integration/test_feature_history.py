
import numpy as np
import pandas as pd

from app.pipeline.features.history import (
    HistoryFeatureEngine,
)


def fixture(n=48):

    return pd.DataFrame({
        "Date": pd.date_range(
            "2020-01-01",
            periods=n,
            freq="MS",
        ),

        "SKU_ID": ["A"] * n,
        "Region": ["India"] * n,

        "Demand_Unconstrained": (
            np.arange(n) + 100
        ),

        "demand_method": [
            "observed_proxy"
        ] * n,

        "row_status": [
            "observed"
        ] * n,
    })


def test_complete_feature_engine():

    result = HistoryFeatureEngine().run(
        fixture()
    )

    assert len(result) == 48

    assert "lag_12" in result

    assert "rolling_12_mean" in result

    assert "demand_class" in result

    assert "origin_month_sin" in result

    assert result.iloc[-1]["lag_1"] == 147


def test_future_append_invariance():

    engine = HistoryFeatureEngine()

    first = engine.run(
        fixture(36)
    )

    full = fixture(48)

    full.loc[
        36:,
        "Demand_Unconstrained",
    ] = 100000

    second = engine.run(full)

    second = second[
        second["Origin"] <= first["Origin"].max()
    ]

    pd.testing.assert_frame_equal(
        first.reset_index(drop=True),
        second.reset_index(drop=True),
        check_dtype=False,
    )


def test_explicit_origin_cutoff():

    result = HistoryFeatureEngine().run(
        fixture(48),
        as_of="2022-12-01",
    )

    assert len(result) == 36

    assert result["Origin"].max() == (
        pd.Timestamp("2022-12-01")
    )


def test_unrestricted_targets_excluded():

    df = fixture()

    df["cycle_support"] = 1.0

    df["final_anomaly"] = "A01"

    df["requested_demand"] = 9999

    result = HistoryFeatureEngine().run(df)

    forbidden = {
        "Demand_Unconstrained",
        "history_demand",
        "cycle_support",
        "final_anomaly",
        "requested_demand",
    }

    assert not (
        forbidden & set(result.columns)
    )


def test_original_input_unchanged():

    df = fixture()

    original = df.copy(deep=True)

    HistoryFeatureEngine().run(df)

    pd.testing.assert_frame_equal(
        original,
        df,
    )


def test_feature_summary():

    engine = HistoryFeatureEngine()

    result = engine.run(
        fixture()
    )

    summary = engine.summary(result)

    assert summary["rows"] == 48

    assert summary["series_count"] == 1

    assert summary["feature_count"] == (
        len(result.columns) - 4
    )
