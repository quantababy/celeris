
import numpy as np
import pandas as pd
import pytest

from app.pipeline.anomalies.statistical import (
    StatisticalDetector,
)


def make_grid(values):

    n = len(values)

    return pd.DataFrame({
        "Date": pd.date_range(
            "2020-01-01",
            periods=n,
            freq="MS",
        ),

        "SKU_ID": ["A"] * n,
        "Region": ["India"] * n,

        "Units_Observed": values,
        "row_status": ["observed"] * n,
    })


def history():

    return [
        95, 100, 105, 98,
        102, 96, 104, 100,
        99, 101, 97, 103,
    ]


def test_normal_demand():

    result = StatisticalDetector().evaluate(
        103,
        history(),
    )

    assert not result.detected


def test_extreme_spike():

    result = StatisticalDetector().evaluate(
        500,
        history(),
    )

    assert result.detected
    assert result.anomaly_type == "A01"


def test_extreme_drop():

    result = StatisticalDetector().evaluate(
        10,
        history(),
    )

    assert result.detected
    assert result.anomaly_type == "A02"


def test_unexpected_zero():

    result = StatisticalDetector().evaluate(
        0,
        history(),
    )

    assert result.detected
    assert result.anomaly_type == "A03"


def test_zero_mad():

    result = StatisticalDetector().evaluate(
        200,
        [100] * 12,
    )

    assert result.detected

    assert result.robust_z is None

    assert result.method == "flat_baseline"


def test_zero_baseline():

    result = StatisticalDetector().evaluate(
        100,
        [0] * 12,
    )

    assert result.detected
    assert result.relative_deviation is None


def test_insufficient_history():

    result = StatisticalDetector().evaluate(
        500,
        [100, 110],
    )

    assert not result.detected

    assert result.method == (
        "insufficient_history"
    )


def test_small_absolute_change_ignored():

    result = StatisticalDetector().evaluate(
        2,
        [1] * 12,
    )

    assert not result.detected


def test_unknown_demand_excluded():

    df = make_grid(
        history() + [0]
    )

    df.loc[
        df.index[-1],
        "row_status",
    ] = "unknown"

    result = StatisticalDetector().detect(df)

    assert not result.iloc[-1]["stat_detected"]


def test_current_value_not_in_baseline():

    df = make_grid(
        [100] * 12 + [1000]
    )

    result = StatisticalDetector().detect(df)

    assert result.iloc[-1]["stat_baseline"] == 100

    assert result.iloc[-1]["stat_detected"]


def test_no_future_leakage():

    detector = StatisticalDetector()

    df = make_grid(
        history() + [300]
    )

    extended = make_grid(
        history() + [300, 10000, 50000]
    )

    first = detector.detect(df)

    second = detector.detect(extended)

    pd.testing.assert_frame_equal(
        first.reset_index(drop=True),
        second.iloc[:len(first)]
        .reset_index(drop=True),
    )


def test_invalid_duplicate_grid():

    df = make_grid(history())

    df = pd.concat(
        [df, df.iloc[:1]],
        ignore_index=True,
    )

    with pytest.raises(
        ValueError,
        match="Duplicate monthly",
    ):

        StatisticalDetector().detect(df)
