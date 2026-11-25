
import pandas as pd

from app.pipeline.anomalies.seasonal import (
    SeasonalDetector,
)


def make_grid():

    dates = pd.date_range(
        "2020-01-01",
        periods=60,
        freq="MS",
    )

    return pd.DataFrame({
        "Date": dates,

        "SKU_ID": ["A"] * len(dates),
        "Region": ["India"] * len(dates),

        "Units_Observed": [
            300 if date.month == 12 else 100
            for date in dates
        ],

        "row_status": [
            "observed"
        ] * len(dates),
    })


def test_normal_seasonal_peak():

    df = make_grid()

    result = SeasonalDetector().detect(df)

    last = result.iloc[-1]

    assert last["seasonal_baseline"] == 300

    assert not last["seasonal_detected"]


def test_abnormal_seasonal_peak():

    df = make_grid()

    df.loc[
        df.index[-1],
        "Units_Observed",
    ] = 900

    result = SeasonalDetector().detect(df)

    assert result.iloc[-1]["seasonal_detected"]

    assert (
        result.iloc[-1]["seasonal_direction"]
        == "above"
    )


def test_seasonal_demand_drop():

    detector = SeasonalDetector()

    result = detector.evaluate(
        10,
        [100, 110, 105],
    )

    assert result["seasonal_detected"]

    assert (
        result["seasonal_direction"]
        == "below"
    )


def test_insufficient_seasonal_history():

    result = SeasonalDetector().evaluate(
        1000,
        [100, 110],
    )

    assert not result["seasonal_detected"]


def test_zero_seasonal_baseline():

    result = SeasonalDetector().evaluate(
        100,
        [0, 0, 0],
    )

    assert result["seasonal_detected"]

    assert result[
        "seasonal_relative_deviation"
    ] is None


def test_no_future_seasonal_leakage():

    df = make_grid()

    detector = SeasonalDetector()

    first = detector.detect(
        df.iloc[:48]
    )

    extended = detector.detect(df)

    pd.testing.assert_frame_equal(
        first.reset_index(drop=True),
        extended.iloc[:48].reset_index(drop=True),
    )
