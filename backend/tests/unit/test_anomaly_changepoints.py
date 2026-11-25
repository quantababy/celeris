
import pandas as pd

from app.pipeline.anomalies.changepoints import (
    ChangePointDetector,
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


def test_stable_demand():

    result = ChangePointDetector().evaluate(
        [100] * 12,
        [100, 105, 98],
    )

    assert not result["shift_detected"]


def test_persistent_upward_shift():

    result = ChangePointDetector().evaluate(
        [100] * 12,
        [180, 190, 200],
    )

    assert result["shift_detected"]

    assert (
        result["shift_anomaly_type"]
        == "A06"
    )


def test_persistent_downward_shift():

    result = ChangePointDetector().evaluate(
        [100] * 12,
        [40, 45, 50],
    )

    assert result["shift_detected"]

    assert (
        result["shift_anomaly_type"]
        == "A07"
    )


def test_isolated_spike_not_regime_change():

    result = ChangePointDetector().evaluate(
        [100] * 12,
        [100, 1000, 100],
    )

    assert not result["shift_detected"]


def test_insufficient_reference_history():

    result = ChangePointDetector().evaluate(
        [100] * 3,
        [200] * 3,
    )

    assert not result["shift_detected"]


def test_zero_reference():

    result = ChangePointDetector().evaluate(
        [0] * 12,
        [100] * 3,
    )

    assert result["shift_detected"]

    assert result["shift_relative"] is None


def test_consecutive_months_required():

    df = make_grid(
        [100] * 12 + [200, 200, 200]
    )

    df = df.drop(index=13)

    result = ChangePointDetector().detect(df)

    assert not result.iloc[-1]["shift_detected"]


def test_no_future_leakage():

    detector = ChangePointDetector()

    df = make_grid(
        [100] * 12 + [200] * 3
    )

    extended = make_grid(
        [100] * 12 + [200] * 3 + [5000] * 3
    )

    first = detector.detect(df)

    second = detector.detect(extended)

    pd.testing.assert_frame_equal(
        first.reset_index(drop=True),
        second.iloc[:len(first)]
        .reset_index(drop=True),
    )
