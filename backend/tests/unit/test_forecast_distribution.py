
import numpy as np
import pytest

from app.pipeline.forecasting.distribution import (
    hurdle_quantiles,
    scaled_positive_sizes,
)


def test_median_zero():

    result = hurdle_quantiles(
        0.30,
        [100] * 20,
    )

    np.testing.assert_allclose(
        result,
        [0, 0, 100],
    )


def test_high_occurrence_probability():

    result = hurdle_quantiles(
        0.95,
        [100] * 20,
    )

    np.testing.assert_allclose(
        result,
        [100, 100, 100],
    )


def test_no_occurrence():

    result = hurdle_quantiles(
        0,
        [],
    )

    assert np.all(result == 0)


def test_missing_positive_sizes():

    result = hurdle_quantiles(
        0.30,
        [],
    )

    assert result[0] == 0
    assert result[1] == 0

    assert np.isnan(result[2])


def test_invalid_probability():

    with pytest.raises(ValueError):

        hurdle_quantiles(
            1.5,
            [100] * 20,
        )


def test_scaled_positive_sizes():

    result = scaled_positive_sizes(
        [50, 100, 150],

        expected_positive_size=200,
    )

    assert result.mean() == pytest.approx(
        200
    )


def test_quantile_order():

    result = hurdle_quantiles(
        0.75,
        list(range(1, 101)),
    )

    assert (
        np.diff(result) >= 0
    ).all()
