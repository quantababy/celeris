
import numpy as np
import pandas as pd
import pytest

from app.pipeline.forecasting.validation import (
    repair_quantiles,
    validate_probabilistic,
)

from app.pipeline.forecasting.calibration import (
    evaluate_probabilistic,
)


def fixture():

    return pd.DataFrame({

        "Origin": pd.to_datetime([
            "2026-10-01"
        ]),

        "Target_Date": pd.to_datetime([
            "2026-11-01"
        ]),

        "SKU_ID": ["A"],

        "Region": ["India"],

        "Horizon": [1],

        "Point_Forecast": [105],

        "P10": [80.0],

        "P50": [100.0],

        "P90": [120.0],

        "Quantile_Method": [
            "quantile_ml"
        ],
    })


def test_quantile_crossing_repair():

    result, crossing = repair_quantiles([
        [120, 100, 80],
    ])

    assert crossing[0]

    assert result.tolist() == [
        [80, 100, 120]
    ]


def test_negative_quantile_repair():

    result, _ = repair_quantiles([
        [-10, 0, 100],
    ])

    assert result[0, 0] == 0


def test_partial_missing_quantiles():

    result, _ = repair_quantiles([
        [0, np.nan, 100],
    ])

    assert np.isnan(result).all()


def test_valid_probabilistic_forecast():

    validate_probabilistic(
        fixture()
    )


def test_crossing_contract_rejected():

    frame = fixture()

    frame["P10"] = 200

    with pytest.raises(ValueError):

        validate_probabilistic(frame)


def test_explicit_abstention():

    frame = fixture()

    frame[
        ["P10", "P50", "P90"]
    ] = np.nan

    frame["Quantile_Method"] = (
        "unavailable"
    )

    validate_probabilistic(frame)


def test_perfect_interval_coverage():

    frame = fixture()

    frame["Actual"] = 100

    result = evaluate_probabilistic(
        frame
    )

    assert result[
        "empirical_coverage"
    ] == 1

    assert result["pinball_p50"] == 0


def test_discrete_quantile_calibration():

    frame = pd.DataFrame({

        "Actual": [0, 0, 0, 100],

        "P10": [0] * 4,

        "P50": [0] * 4,

        "P90": [100] * 4,
    })

    result = evaluate_probabilistic(
        frame
    )

    assert result["p50_below_rate"] == 0

    assert result[
        "p50_at_or_below_rate"
    ] == 0.75

    assert result[
        "p50_calibration_gap"
    ] == 0
