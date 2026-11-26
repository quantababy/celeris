
import numpy as np
import pandas as pd
import pytest

from app.pipeline.forecasting.residuals import (
    ResidualCalibrator,
)


def evidence():

    records = []

    for origin in pd.to_datetime([
        "2024-01-01",
        "2024-02-01",
    ]):

        for horizon in [1, 2, 3]:

            target = origin + pd.DateOffset(
                months=horizon
            )

            records.append({

                "Origin": origin,

                "Target_Date": target,

                "SKU_ID": "A",

                "Region": "India",

                "Horizon": horizon,

                "Model": "selected_policy",

                "Prediction": 100,

                "Actual": 110,

                "Label_Available_Date":
                    target,

                "Demand_Class": "smooth",

                "Product_Family": "Brakes",

                "Horizon_Band": "01-03",
            })

    return pd.DataFrame(records)


def current():

    return {
        "Origin": pd.Timestamp(
            "2024-06-01"
        ),

        "SKU_ID": "A",

        "Region": "India",

        "Prediction": 120,

        "Demand_Class": "smooth",

        "Product_Family": "Brakes",

        "Horizon_Band": "01-03",
    }


def calibrator():

    return ResidualCalibrator(
        minimum_observations=4,
        minimum_origins=2,
    )


def test_residual_adjustment():

    result = calibrator().fit(
        evidence(),
        "2024-06-01",
    ).estimate(current())

    assert result["P10"] == 130

    assert result["P50"] == 130

    assert result["P90"] == 130


def test_specific_segment_selected():

    result = calibrator().fit(
        evidence(),
        "2024-06-01",
    ).estimate(current())

    assert result[
        "Calibration_Level"
    ] == "series_horizon"


def test_insufficient_evidence():

    result = ResidualCalibrator().fit(
        evidence(),
        "2024-06-01",
    ).estimate(current())

    assert np.isnan(result["P50"])


def test_future_residual_invariance():

    source = evidence()

    future = source.copy()

    future["Label_Available_Date"] = (
        pd.Timestamp("2025-01-01")
    )

    future["Actual"] = 999999

    changed = pd.concat(
        [source, future],
        ignore_index=True,
    )

    first = calibrator().fit(
        source,
        "2024-06-01",
    ).estimate(current())

    second = calibrator().fit(
        changed,
        "2024-06-01",
    ).estimate(current())

    assert first == second


def test_negative_quantiles_clipped():

    source = evidence()

    source["Actual"] = 0

    row = current()

    row["Prediction"] = 10

    result = calibrator().fit(
        source,
        "2024-06-01",
    ).estimate(row)

    assert result["P10"] == 0

    assert result["P90"] == 0


def test_wrong_origin_rejected():

    engine = calibrator().fit(
        evidence(),
        "2024-06-01",
    )

    row = current()

    row["Origin"] = pd.Timestamp(
        "2024-07-01"
    )

    with pytest.raises(ValueError):

        engine.estimate(row)
