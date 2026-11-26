
import numpy as np
import pandas as pd
import pytest

from app.pipeline.forecasting.coldstart import (
    ColdStartForecaster,
)


def test_predecessor_estimate():

    value, method = (
        ColdStartForecaster().estimate({
            "rolling_12_count": 0,
            "predecessor_rolling_6_mean": 150,
        })
    )

    assert value == 150

    assert method == "predecessor_mean"


def test_predecessor_transfer():

    value, _ = ColdStartForecaster(
        predecessor_transfer_factor=0.8
    ).estimate({
        "rolling_12_count": 0,
        "predecessor_rolling_6_mean": 100,
    })

    assert value == pytest.approx(80)


def test_family_region_fallback():

    value, method = (
        ColdStartForecaster().estimate({
            "rolling_12_count": 0,

            "hierarchy_family_region_coverage":
                1.0,

            "hierarchy_family_region_peer_mean":
                200,
        })
    )

    assert value == 200

    assert method == "family_region_peer_mean"


def test_low_peer_coverage():

    value, method = (
        ColdStartForecaster().estimate({
            "rolling_12_count": 0,

            "hierarchy_family_coverage":
                0.5,

            "hierarchy_family_peer_mean":
                200,
        })
    )

    assert np.isnan(value)

    assert method == "unavailable"


def test_established_product_abstains():

    value, _ = ColdStartForecaster().estimate({
        "rolling_12_count": 12,
        "predecessor_rolling_6_mean": 100,
    })

    assert np.isnan(value)


def test_portfolio_disabled_by_default():

    value, _ = ColdStartForecaster().estimate({
        "rolling_12_count": 0,

        "hierarchy_portfolio_coverage": 1.0,

        "hierarchy_portfolio_peer_mean": 200,
    })

    assert np.isnan(value)


def test_missing_information_not_zero():

    value, _ = ColdStartForecaster().estimate({
        "rolling_12_count": 0,
    })

    assert np.isnan(value)


def test_forecast_contract():

    frame = pd.DataFrame({
        "Origin": ["2026-10-01"],

        "Target_Date": ["2026-11-01"],

        "SKU_ID": ["NEW"],

        "Region": ["India"],

        "Horizon": [1],

        "rolling_12_count": [0],

        "predecessor_rolling_6_mean": [120],
    })

    result = ColdStartForecaster().predict(
        frame
    )

    assert result.iloc[0][
        "Prediction"
    ] == 120
