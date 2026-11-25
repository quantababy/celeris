import pandas as pd

from app.pipeline.anomalies.cycles import (
    OrderingCycleDetector,
)


def make_grid():

    dates = pd.date_range(
        "2020-01-01",
        periods=25,
        freq="MS",
    )

    values = [
        100 if i % 3 == 0 else 0
        for i in range(len(dates))
    ]

    return pd.DataFrame({
        "Date": dates,
        "SKU_ID": ["A"] * len(dates),
        "Region": ["India"] * len(dates),
        "Units_Observed": values,
        "row_status": ["observed"] * len(dates),
    })


def test_normal_ordering_cycle():

    result = OrderingCycleDetector().detect(
        make_grid()
    )

    assert result.iloc[-1][
        "cycle_estimate"
    ] == 3

    assert not result.iloc[-1][
        "cycle_detected"
    ]


def test_missed_scheduled_order():

    frame = make_grid()

    frame.loc[
        frame.index[-1],
        "Units_Observed",
    ] = 0

    result = OrderingCycleDetector().detect(
        frame
    )

    assert result.iloc[-1][
        "cycle_detected"
    ]


def test_unknown_month_not_flagged_as_zero():

    frame = make_grid()

    frame.loc[
        frame.index[-1],
        "Units_Observed",
    ] = None

    frame.loc[
        frame.index[-1],
        "row_status",
    ] = "unknown"

    result = OrderingCycleDetector().detect(
        frame
    )

    assert not result.iloc[-1][
        "cycle_detected"
    ]


def test_insufficient_history():

    result = OrderingCycleDetector().detect(
        make_grid().iloc[:5]
    )

    assert not result[
        "cycle_detected"
    ].any()


def test_cycle_no_future_leakage():

    frame = make_grid()

    detector = OrderingCycleDetector()

    first = detector.detect(
        frame.iloc[:20]
    )

    full = detector.detect(frame)

    pd.testing.assert_frame_equal(
        first.reset_index(drop=True),

        full.iloc[:20].reset_index(
            drop=True
        ),
        check_dtype=False,
    )