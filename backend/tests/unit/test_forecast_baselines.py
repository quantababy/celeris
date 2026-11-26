
import numpy as np
import pandas as pd
import pytest

from app.pipeline.forecasting.baselines import (
    naive,
    historical_mean,
    seasonal_reference,
    seasonal_naive,
    seasonal_trend,
    annual_growth,
)


def series(values):

    return pd.Series(
        values,

        index=pd.date_range(
            "2023-01-01",
            periods=len(values),
            freq="MS",
        ),

        dtype=float,
    )


def test_naive():

    assert naive(
        series([100, 110, 120])
    ) == 120


def test_naive_skips_unknown():

    assert naive(
        series([100, 120, np.nan])
    ) == 120


def test_recorded_zero_preserved():

    assert naive(
        series([100, 120, 0])
    ) == 0


def test_empty_history():

    assert np.isnan(
        naive(series([]))
    )


def test_historical_mean():

    result = historical_mean(
        series([100, 110, 120])
    )

    assert result == 110


def test_mean_insufficient_history():

    result = historical_mean(
        series([100, np.nan, 120])
    )

    assert np.isnan(result)


def test_seasonal_naive():

    history = series(
        list(range(1, 13)) * 2
    )

    result = seasonal_naive(
        history,
        "2025-03-01",
    )

    assert result == 3


def test_seasonal_second_cycle():

    history = series(
        list(range(1, 13)) * 2
    )

    value, cycles = seasonal_reference(
        history,
        "2026-03-01",
    )

    assert value == 3

    assert cycles == 2


def test_missing_season_uses_older_cycle():

    history = series(
        list(range(1, 13)) * 2
    )

    history.loc[
        "2024-03-01"
    ] = np.nan

    result = seasonal_naive(
        history,
        "2025-03-01",
    )

    assert result == 3


def test_seasonal_history_unavailable():

    result = seasonal_naive(
        series([100, 110]),
        "2023-03-01",
    )

    assert np.isnan(result)


def test_annual_growth():

    history = series(
        [100] * 12 + [120] * 12
    )

    assert annual_growth(
        history
    ) == pytest.approx(0.20)


def test_growth_bound():

    history = series(
        [100] * 12 + [500] * 12
    )

    assert annual_growth(
        history
    ) == pytest.approx(0.50)


def test_seasonal_trend():

    history = series(
        [100] * 12 + [120] * 12
    )

    result = seasonal_trend(
        history,
        "2025-01-01",
    )

    assert result == pytest.approx(144)


def test_seasonal_trend_long_horizon():

    history = series(
        [100] * 12 + [120] * 12
    )

    result = seasonal_trend(
        history,
        "2026-01-01",
    )

    assert result == pytest.approx(172.8)
