
import pytest

from app.pipeline.features.intermittency import (
    IntermittencyFeatures,
)


def test_smooth_demand():

    result = IntermittencyFeatures().evaluate(
        [100] * 24
    )

    assert result["demand_class"] == "smooth"

    assert result["intermittency_adi"] == 1.0

    assert result["intermittency_cv2"] == 0


def test_erratic_demand():

    result = IntermittencyFeatures().evaluate(
        [10, 200] * 12
    )

    assert result["demand_class"] == "erratic"


def test_intermittent_demand():

    result = IntermittencyFeatures().evaluate(
        [100, 0, 0] * 8
    )

    assert result["demand_class"] == (
        "intermittent"
    )

    assert result["intermittency_adi"] == 3


def test_lumpy_demand():

    result = IntermittencyFeatures().evaluate(
        [10, 0, 0, 200, 0, 0] * 4
    )

    assert result["demand_class"] == "lumpy"


def test_all_zero():

    result = IntermittencyFeatures().evaluate(
        [0] * 24
    )

    assert result["demand_class"] == "all_zero"

    assert result["intermittency_adi"] is None


def test_insufficient_history():

    result = IntermittencyFeatures().evaluate(
        [100] * 5
    )

    assert result["demand_class"] == (
        "insufficient_history"
    )


def test_single_positive_observation():

    result = IntermittencyFeatures().evaluate(
        [0] * 23 + [100]
    )

    assert result["demand_class"] == (
        "sparse_insufficient"
    )


def test_missing_values_not_counted_as_zero():

    result = IntermittencyFeatures().evaluate(
        [100] * 20 + [float("nan")] * 4
    )

    assert result[
        "intermittency_zero_rate"
    ] == 0

    assert result[
        "intermittency_coverage"
    ] == pytest.approx(20 / 24)
