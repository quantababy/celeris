
import numpy as np
import pandas as pd
import pytest

from app.pipeline.product_intelligence.contracts import (
    prepare_history,
)

from app.pipeline.product_intelligence.demand_trends import (
    DemandTrendEngine,
)

from app.pipeline.product_intelligence.lifecycle import (
    LifecycleIntelligence,
)


def history(previous=100, recent=130):

    dates = pd.date_range(
        "2025-01-01",
        periods=24,
        freq="MS",
    )

    demand = np.array(

        [previous] * 12

        + [recent] * 12,

        dtype=float,
    )

    return pd.DataFrame({

        "Date": dates,

        "SKU_ID": "A",

        "Region": "India",

        "Units_Observed": demand,

        "Demand_Unconstrained": demand,

        "Demand_Adjustment": 0.0,

        "demand_method": "observed_proxy",

        "row_status": "observed",
    })


def master(**changes):

    return pd.DataFrame({

        "SKU_ID": ["A"],

        "Product_Family": ["Brakes"],

        "Launch_Date": ["2020-01-01"],

        "EOL_Date": [None],

        **changes,
    })


@pytest.mark.parametrize(

    "previous,recent,behavior",

    [
        (100, 130, "growth"),
        (100, 105, "stable"),
        (100, 60, "decline"),
        (100, 0, "decline"),
        (0, 100, "emerging"),
        (0, 0, "dormant"),
    ],
)
def test_demand_behavior(
    previous,
    recent,
    behavior,
):

    result = DemandTrendEngine().run(

        history(previous, recent),

        "2026-12-01",
    )

    assert result.iloc[0][
        "demand_behavior"
    ] == behavior


def test_seasonally_matched_growth():

    result = DemandTrendEngine().run(

        history(),

        "2026-12-01",
    ).iloc[0]

    assert result["yoy_growth_pct"] == (
        pytest.approx(30.0)
    )

    assert result["comparable_months"] == 6


def test_missing_history_not_zero():

    frame = history()

    frame.loc[
        frame.index[-3:],
        "Demand_Unconstrained",
    ] = np.nan

    result = DemandTrendEngine().run(
        frame,
        "2026-12-01",
    ).iloc[0]

    assert result["demand_behavior"] == (
        "insufficient_evidence"
    )

    assert pd.isna(
        result["yoy_growth_pct"]
    )


def test_structural_period_excluded():

    frame = history()

    frame.loc[
        frame.index[-3:],
        "row_status",
    ] = "structural"

    result = DemandTrendEngine().run(

        frame,

        "2026-12-01",
    ).iloc[0]

    assert result["comparable_months"] == 3


def test_inferred_zero_excluded():

    frame = history()

    frame.loc[
        frame.index[-3:],
        "demand_method",
    ] = "inferred_zero"

    result = DemandTrendEngine().run(

        frame,

        "2026-12-01",
    ).iloc[0]

    assert result["comparable_months"] == 3


def test_intermittent_behavior():

    frame = history(
        previous=100,
        recent=300,
    )

    frame.loc[
        frame.index[-6:-2],
        "Demand_Unconstrained",
    ] = 0

    result = DemandTrendEngine().run(

        frame,

        "2026-12-01",
    ).iloc[0]

    assert result["demand_behavior"] == (
        "intermittent"
    )


def test_future_history_ignored():

    frame = history()

    future = frame.iloc[[-1]].copy()

    future["Date"] = pd.Timestamp(
        "2027-01-01"
    )

    future["Demand_Unconstrained"] = 100000

    extended = pd.concat(
        [frame, future],
        ignore_index=True,
    )

    engine = DemandTrendEngine()

    pd.testing.assert_frame_equal(

        engine.run(frame, "2026-12-01"),

        engine.run(extended, "2026-12-01"),
    )


def test_duplicate_history_rejected():

    frame = history()

    with pytest.raises(ValueError):

        prepare_history(
            pd.concat([frame, frame])
        )


def test_negative_demand_rejected():

    frame = history()

    frame.loc[
        0,
        "Demand_Unconstrained",
    ] = -1

    with pytest.raises(ValueError):

        prepare_history(frame)


def test_negative_adjustment_preserved():

    frame = history()

    frame.loc[
        0,
        "Demand_Adjustment",
    ] = -20

    assert prepare_history(frame).iloc[0][
        "Demand_Adjustment"
    ] == -20


def test_lifecycle_unverified():

    result = LifecycleIntelligence().run(

        master(),

        "2026-10-01",
    ).iloc[0]

    assert result[
        "reported_lifecycle_stage"
    ] == "mature"

    assert result[
        "lifecycle_stage"
    ] == "unknown"

    assert not result[
        "master_metadata_verified"
    ]


@pytest.mark.parametrize(

    "launch,eol,expected",

    [

        (
            "2027-01-01",
            None,
            "prelaunch",
        ),

        (
            "2026-07-01",
            None,
            "launch",
        ),

        (
            "2025-01-01",
            None,
            "active",
        ),

        (
            "2020-01-01",
            None,
            "mature",
        ),

        (
            "2020-01-01",
            "2027-01-01",
            "approaching_eol",
        ),

        (
            "2020-01-01",
            "2026-01-01",
            "post_eol",
        ),
    ],
)
def test_verified_lifecycle(
    launch,
    eol,
    expected,
):

    result = LifecycleIntelligence().run(

        master(
            Launch_Date=[launch],
            EOL_Date=[eol],
        ),

        "2026-10-01",

        contracts_confirmed=True,
    ).iloc[0]

    assert result["lifecycle_stage"] == (
        expected
    )


def test_master_conflict_blocks_status():

    unresolved = pd.DataFrame({

        "SKU_ID": ["A"],

        "_lifecycle_status": [
            "possible_master_eol_error"
        ],
    })

    result = LifecycleIntelligence().run(

        master(),

        "2026-10-01",

        unresolved=unresolved,

        contracts_confirmed=True,
    ).iloc[0]

    assert result["lifecycle_stage"] == "unknown"

    assert result["metadata_status"] == (
        "conflicting_history"
    )


def test_invalid_master_dates():

    result = LifecycleIntelligence().run(

        master(
            Launch_Date=["invalid"]
        ),

        "2026-10-01",

        contracts_confirmed=True,
    ).iloc[0]

    assert result["metadata_status"] == (
        "invalid_master"
    )


def test_eol_before_launch():

    result = LifecycleIntelligence().run(

        master(
            EOL_Date=["2019-01-01"]
        ),

        "2026-10-01",

        contracts_confirmed=True,
    ).iloc[0]

    assert result["lifecycle_stage"] == (
        "unknown"
    )


def test_history_immutable():

    frame = history()

    original = frame.copy(deep=True)

    DemandTrendEngine().run(

        frame,

        "2026-12-01",
    )

    pd.testing.assert_frame_equal(
        frame,
        original,
    )
