
import numpy as np
import pytest

from app.pipeline.drivers.significance import (
    paired_correlation,
    circular_shift_test,
    adjust_pvalues,
)


def test_perfect_correlation():

    x = np.arange(20)

    correlation, pairs = (
        paired_correlation(
            x,
            x * 5,
        )
    )

    assert correlation == pytest.approx(1)

    assert pairs == 20


def test_negative_correlation():

    x = np.arange(20)

    correlation, _ = (
        paired_correlation(
            x,
            -x,
        )
    )

    assert correlation == pytest.approx(-1)


def test_constant_series():

    correlation, _ = (
        paired_correlation(
            [1] * 20,
            np.arange(20),
        )
    )

    assert np.isnan(correlation)


def test_missing_observations():

    correlation, pairs = (
        paired_correlation(
            [1, 2, np.nan, 4],
            [2, 4, 6, 8],
        )
    )

    assert pairs == 3

    assert correlation == pytest.approx(1)


def test_circular_shift_significance():

    rng = np.random.default_rng(42)

    values = rng.normal(
        size=100
    )

    result = circular_shift_test(
        values,
        values,
    )

    assert result[
        "correlation"
    ] == pytest.approx(1)

    assert result["p_value"] <= 0.05


def test_bh_correction():

    result = adjust_pvalues(
        [0.01, 0.04, 0.03],
        method="bh",
    )

    assert np.allclose(
        result,
        [0.03, 0.04, 0.04],
    )


def test_by_more_conservative():

    values = [
        0.001, 0.01, 0.05
    ]

    bh = adjust_pvalues(
        values,
        method="bh",
    )

    by = adjust_pvalues(
        values,
        method="by",
    )

    assert np.all(by >= bh)


def test_missing_pvalues_preserved():

    result = adjust_pvalues(
        [0.01, np.nan, 0.05]
    )

    assert np.isnan(result[1])


def test_invalid_pvalues():

    with pytest.raises(ValueError):

        adjust_pvalues(
            [-0.1, 1.2]
        )
