
import numpy as np
import pytest

from app.pipeline.forecasting.metrics import (
    point_metrics,
    mase_scale,
    pinball_loss,
    interval_metrics,
)


def test_perfect_prediction():

    result = point_metrics(
        [100, 200],
        [100, 200],
    )

    assert result["mae"] == 0
    assert result["rmse"] == 0
    assert result["wape"] == 0
    assert result["bias_units"] == 0


def test_mae_rmse():

    result = point_metrics(
        [100, 200],
        [90, 220],
    )

    assert result["mae"] == 15

    assert result["rmse"] == pytest.approx(
        np.sqrt(250)
    )


def test_wape():

    result = point_metrics(
        [100, 200],
        [90, 220],
    )

    assert result["wape"] == 10


def test_forecast_bias():

    result = point_metrics(
        [100, 200],
        [110, 220],
    )

    assert result["bias_pct"] == 10

    assert result["bias_units"] == 30


def test_underforecast_bias():

    result = point_metrics(
        [100, 200],
        [90, 180],
    )

    assert result["bias_pct"] == -10


def test_zero_demand_wape_undefined():

    result = point_metrics(
        [0, 0],
        [0, 10],
    )

    assert result["wape"] is None

    assert result["mae"] == 5


def test_smape_zero_pair():

    result = point_metrics(
        [0],
        [0],
    )

    assert result["smape"] == 0


def test_missing_prediction_coverage():

    result = point_metrics(
        [100, 200, 300],
        [100, np.nan, 300],
    )

    assert result["coverage"] == pytest.approx(
        2 / 3
    )

    assert result[
        "scored_observations"
    ] == 2


def test_missing_actual_excluded():

    result = point_metrics(
        [100, np.nan],
        [100, 200],
    )

    assert result[
        "eligible_observations"
    ] == 1

    assert result["coverage"] == 1


def test_mase_training_scale():

    result = mase_scale(
        [100, 110, 120, 130],
        season_length=1,
    )

    assert result == 10


def test_mase():

    result = point_metrics(
        [100, 200],
        [90, 220],
        scale=10,
    )

    assert result["mase"] == 1.5


def test_constant_mase_scale():

    assert np.isnan(
        mase_scale(
            [100] * 24,
            season_length=12,
        )
    )


def test_pinball_loss():

    result = pinball_loss(
        [100],
        [80],
        quantile=0.90,
    )

    assert result == pytest.approx(18)


def test_interval_coverage():

    result = interval_metrics(
        [100, 200, 300],

        [80, 180, 280],

        [120, 220, 290],
    )

    assert result[
        "empirical_coverage"
    ] == pytest.approx(2 / 3)


def test_interval_width():

    result = interval_metrics(
        [100],
        [80],
        [120],
    )

    assert result[
        "mean_interval_width"
    ] == 40


def test_crossing_interval_rejected():

    with pytest.raises(ValueError):

        interval_metrics(
            [100],
            [120],
            [80],
        )
