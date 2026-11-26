
import numpy as np
import pandas as pd

from app.pipeline.drivers.leadlag import (
    LeadLagAnalyzer,
)


def fixture():

    rng = np.random.default_rng(42)

    dates = pd.date_range(
        "2019-01-01",
        periods=94,
        freq="MS",
    )

    changes = rng.normal(
        0, 5, len(dates)
    )

    macro = pd.Series(
        100 + np.cumsum(changes),
        index=dates,
    )

    demand = pd.Series(
        1000 + np.cumsum(
            macro.diff()
            .shift(2)
            .fillna(0)
            .to_numpy()
            * 5
        ),

        index=dates,
    )

    snapshot = pd.DataFrame({
        "Date": dates,

        "Indicator": "industrial",

        "Value": macro.to_numpy(),

        "Kind": "actual",
    })

    return demand, snapshot


def test_known_two_month_lead():

    demand, snapshot = fixture()

    result = LeadLagAnalyzer().analyze(
        demand,
        snapshot,
        origin="2026-10-01",
    )

    assert result.iloc[0]["Lag"] == 2

    assert result.iloc[0][
        "Correlation"
    ] > 0.99


def test_complete_lag_range():

    demand, snapshot = fixture()

    result = LeadLagAnalyzer().analyze(
        demand,
        snapshot,
        origin="2026-10-01",
    )

    assert set(result["Lag"]) == set(
        range(13)
    )


def test_negative_relationship():

    demand, snapshot = fixture()

    result = LeadLagAnalyzer().analyze(
        2000 - demand,
        snapshot,
        origin="2026-10-01",
    )

    assert result.iloc[0]["Lag"] == 2

    assert result.iloc[0][
        "Correlation"
    ] < -0.99


def test_future_demand_excluded():

    demand, snapshot = fixture()

    engine = LeadLagAnalyzer()

    first = engine.analyze(
        demand,
        snapshot,
        origin="2024-12-01",
    )

    changed = demand.copy()

    changed.loc[
        changed.index > "2024-12-01"
    ] = 999999

    second = engine.analyze(
        changed,
        snapshot,
        origin="2024-12-01",
    )

    pd.testing.assert_frame_equal(
        first,
        second,
    )


def test_projection_not_used():

    demand, snapshot = fixture()

    snapshot["Kind"] = "projection"

    result = LeadLagAnalyzer().analyze(
        demand,
        snapshot,
        origin="2026-10-01",
    )

    assert result.empty


def test_insufficient_pairs():

    demand, snapshot = fixture()

    result = LeadLagAnalyzer().analyze(
        demand,
        snapshot,
        origin="2019-06-01",
    )

    assert result[
        "Correlation"
    ].isna().all()
