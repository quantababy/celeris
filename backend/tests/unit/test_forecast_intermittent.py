
import numpy as np
import pytest

from app.pipeline.forecasting.intermittent import (
    IntermittentForecaster,
    observed_suffix,
)


def test_observed_suffix():

    result = observed_suffix([
        100, 0, np.nan, 0, 100, 0
    ])

    assert result.tolist() == [
        0, 100, 0
    ]


def test_regular_demand_croston():

    result = IntermittentForecaster().croston(
        [100] * 24
    )

    assert result == pytest.approx(100)


def test_regular_order_interval():

    history = [0, 0, 90] * 8

    result = IntermittentForecaster().croston(
        history
    )

    assert result == pytest.approx(30)


def test_sba_bias_adjustment():

    engine = IntermittentForecaster(
        alpha=0.10
    )

    history = [0, 0, 90] * 8

    assert engine.sba(
        history
    ) == pytest.approx(28.5)


def test_tsb_regular_demand():

    result = IntermittentForecaster().tsb(
        [100] * 24
    )

    assert result == pytest.approx(100)


def test_tsb_declining_occurrence():

    engine = IntermittentForecaster()

    history = [0, 0, 100] * 8

    before = engine.tsb(history)

    after = engine.tsb(
        history + [0] * 12
    )

    assert after < before


def test_tsb_probability_decay():

    engine = IntermittentForecaster(
        beta=0.10
    )

    history = [100] * 24

    result = engine.tsb(
        history + [0] * 12
    )

    assert result == pytest.approx(
        100 * 0.9 ** 12
    )


def test_all_zero_history():

    engine = IntermittentForecaster()

    assert engine.croston([0] * 24) == 0

    assert engine.sba([0] * 24) == 0

    assert engine.tsb([0] * 24) == 0


def test_insufficient_history():

    result = IntermittentForecaster().croston(
        [100, 0, 0]
    )

    assert np.isnan(result)


def test_insufficient_positive_orders():

    result = IntermittentForecaster().croston(
        [0] * 23 + [100]
    )

    assert np.isnan(result)


def test_unknown_demand_not_treated_as_zero():

    engine = IntermittentForecaster()

    result = engine.tsb(
        [100] * 24 + [np.nan]
    )

    assert np.isnan(result)


def test_invalid_smoothing_parameter():

    with pytest.raises(ValueError):

        IntermittentForecaster(
            alpha=1.5
        )
