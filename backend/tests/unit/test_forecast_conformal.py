
import numpy as np
import pandas as pd
import pytest

from app.pipeline.forecasting.conformal import (
    conformal_radius,
    ConformalCalibrator,
)


def test_perfect_interval():

    result = conformal_radius(
        [100] * 10,
        [90] * 10,
        [110] * 10,
    )

    assert result == 0


def test_undercoverage_adjustment():

    result = conformal_radius(
        [120] * 10,
        [90] * 10,
        [110] * 10,
    )

    assert result == 10


def test_small_sample_abstention():

    result = conformal_radius(
        [100],
        [90],
        [110],
    )

    assert result is None


def test_crossing_interval():

    with pytest.raises(ValueError):

        conformal_radius(
            [100],
            [120],
            [80],
        )


def test_calibration_application():

    records = []

    for origin in pd.to_datetime([
        "2024-01-01",
        "2024-02-01",
    ]):

        for horizon in range(1, 7):

            target = origin + pd.DateOffset(
                months=horizon
            )

            records.append({

                "Origin": origin,

                "Target_Date": target,

                "SKU_ID": "A",

                "Region": "India",

                "Horizon": horizon,

                "Horizon_Band": "01-06",

                "Label_Available_Date":
                    target,

                "Actual": 120,

                "P10": 90,

                "P50": 100,

                "P90": 110,
            })

    prior = pd.DataFrame(records)

    engine = ConformalCalibrator(
        minimum_observations=10,
        minimum_origins=2,
    ).fit(
        prior,
        "2024-09-01",
    )

    current = pd.DataFrame({

        "Origin": pd.to_datetime([
            "2024-09-01"
        ]),

        "Horizon_Band": ["01-06"],

        "P10": [90.0],

        "P50": [100.0],

        "P90": [110.0],
    })

    result = engine.apply(current)

    assert result.iloc[0]["P10"] == 80

    assert result.iloc[0]["P90"] == 120

    assert result.iloc[0]["P50"] == 100


def test_missing_calibration_values():

    result = conformal_radius(
        [np.nan] * 10,
        [90] * 10,
        [110] * 10,
    )

    assert result is None
