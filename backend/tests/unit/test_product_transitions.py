
import pandas as pd
import pytest

from app.pipeline.product_intelligence.transitions import (
    ProductTransitionEngine,
)


def master():

    return pd.DataFrame({

        "SKU_ID": ["OLD", "NEW"],

        "Predecessor_SKU": [
            None,
            "OLD",
        ],
    })


def history():

    frames = []

    for sku, demand in [
        ("OLD", 100),
        ("NEW", 150),
    ]:

        frames.append(pd.DataFrame({

            "Date": pd.date_range(
                "2026-05-01",
                periods=6,
                freq="MS",
            ),

            "SKU_ID": sku,

            "Region": "India",

            "Units_Observed": demand,

            "Demand_Unconstrained": demand,

            "Demand_Adjustment": 0.0,

            "demand_method": "observed_proxy",

            "row_status": "observed",
        }))

    return pd.concat(
        frames,
        ignore_index=True,
    )


def test_transition_share():

    result = ProductTransitionEngine().run(

        master(),

        history(),

        "2026-10-01",

        contracts_confirmed=True,
    ).iloc[0]

    assert result["predecessor_demand"] == 600

    assert result["successor_demand"] == 900

    assert result["successor_share_pct"] == 60


def test_unverified_transition():

    result = ProductTransitionEngine().run(

        master(),

        history(),

        "2026-10-01",
    ).iloc[0]

    assert not result["relationship_verified"]

    assert result["transition_status"] == (
        "unverified_relationship"
    )


def test_no_causal_claim():

    result = ProductTransitionEngine().run(

        master(),

        history(),

        "2026-10-01",

        contracts_confirmed=True,
    ).iloc[0]

    assert not result[
        "causal_migration_established"
    ]


def test_self_reference():

    frame = master()

    frame.loc[
        1,
        "Predecessor_SKU",
    ] = "NEW"

    with pytest.raises(
        ValueError,
        match="Self-referencing",
    ):

        ProductTransitionEngine().relationships(
            frame
        )


def test_cycle_rejected():

    frame = master()

    frame.loc[
        0,
        "Predecessor_SKU",
    ] = "NEW"

    with pytest.raises(
        ValueError,
        match="Cyclic",
    ):

        ProductTransitionEngine().relationships(
            frame
        )


def test_unknown_predecessor():

    frame = master()

    frame.loc[
        1,
        "Predecessor_SKU",
    ] = "UNKNOWN"

    with pytest.raises(ValueError):

        ProductTransitionEngine().relationships(
            frame
        )


def test_insufficient_transition_history():

    frame = history()

    frame.loc[
        frame.index[-3:],
        "Demand_Unconstrained",
    ] = None

    result = ProductTransitionEngine().run(

        master(),

        frame,

        "2026-10-01",

        contracts_confirmed=True,
    ).iloc[0]

    assert result["comparable_months"] == 3

    assert pd.isna(
        result["successor_share_pct"]
    )


def test_missing_region_not_zero():

    frame = history()

    frame.loc[
        frame["SKU_ID"].eq("NEW"),
        "Region",
    ] = "Europe"

    result = ProductTransitionEngine().run(

        master(),

        frame,

        "2026-10-01",

        contracts_confirmed=True,
    )

    assert len(result) == 2

    assert result[
        "successor_share_pct"
    ].isna().all()


def test_no_predecessor_mapping():

    result = ProductTransitionEngine().run(

        master().drop(
            columns="Predecessor_SKU"
        ),

        history(),

        "2026-10-01",
    )

    assert result.empty


def test_zero_combined_demand():

    frame = history()

    frame["Demand_Unconstrained"] = 0

    result = ProductTransitionEngine().run(

        master(),

        frame,

        "2026-10-01",

        contracts_confirmed=True,
    ).iloc[0]

    assert result["combined_demand"] == 0

    assert pd.isna(
        result["successor_share_pct"]
    )
