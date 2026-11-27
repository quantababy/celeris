
import pandas as pd
import pytest

from app.pipeline.product_intelligence.engine import (
    ProductIntelligenceEngine,
)


@pytest.fixture
def workspace():

    master = pd.DataFrame({

        "SKU_ID": ["OLD", "NEW"],

        "Product_Family": [
            "Brakes",
            "Brakes",
        ],

        "Launch_Date": [
            "2020-01-01",
            "2026-05-01",
        ],

        "EOL_Date": [
            "2027-01-01",
            None,
        ],

        "Predecessor_SKU": [
            None,
            "OLD",
        ],
    })

    dates = pd.date_range(
        "2025-01-01",
        periods=22,
        freq="MS",
    )

    rows = []

    for sku in ["OLD", "NEW"]:

        for region in ["India", "Europe"]:

            for date in dates:

                if sku == "OLD":

                    units = (

                        100.0

                        if date.year == 2025

                        else 60.0
                    )

                    method = "observed_proxy"
                    status = "observed"

                else:

                    if date < pd.Timestamp(
                        "2026-05-01"
                    ):

                        units = None
                        method = "structural"
                        status = "structural"

                    else:

                        units = 120.0
                        method = "observed_proxy"
                        status = "observed"

                rows.append({

                    "Date": date,

                    "SKU_ID": sku,

                    "Region": region,

                    "Units_Observed": units,

                    "Demand_Unconstrained": units,

                    "Demand_Adjustment": (
                        0.0
                        if units is not None
                        else None
                    ),

                    "demand_method": method,

                    "row_status": status,

                    "stockout_accounting_status": None,

                    "stockout_detected": None,

                    "stockout_shipped": None,

                    "stockout_backordered": None,

                    "stockout_lost_sales": None,

                    "stockout_carried_in": None,

                    "requested_demand": None,

                    "final_anomaly": "none",
                })

    history = pd.DataFrame(rows)

    return master, history


def test_integrated_product_counts(
    workspace,
):

    master, history = workspace

    result = ProductIntelligenceEngine().run(

        master,

        history,

        "2026-10-01",

        master_contracts_confirmed=True,
    )

    assert result["summary"][
        "master_products"
    ] == 2

    assert result["summary"][
        "represented_series"
    ] == 4


def test_lifecycle_count_not_double_counted(
    workspace,
):

    master, history = workspace

    result = ProductIntelligenceEngine().run(

        master,

        history,

        "2026-10-01",

        master_contracts_confirmed=True,
    )

    assert sum(

        result["summary"][
            "lifecycle_counts"
        ].values()

    ) == 2


def test_old_product_decline(workspace):

    master, history = workspace

    result = ProductIntelligenceEngine().run(

        master,

        history,

        "2026-10-01",
    )

    old = result["portfolio"].loc[
        result["portfolio"]["SKU_ID"].eq("OLD")
    ]

    assert old[
        "demand_behavior"
    ].eq("decline").all()

    assert old[
        "yoy_growth_pct"
    ].eq(-40).all()


def test_new_product_not_false_growth(
    workspace,
):

    master, history = workspace

    result = ProductIntelligenceEngine().run(

        master,

        history,

        "2026-10-01",
    )

    new = result["portfolio"].loc[
        result["portfolio"]["SKU_ID"].eq("NEW")
    ]

    assert new[
        "demand_behavior"
    ].eq(
        "insufficient_evidence"
    ).all()


def test_transition_integration(workspace):

    master, history = workspace

    result = ProductIntelligenceEngine().run(

        master,

        history,

        "2026-10-01",

        master_contracts_confirmed=True,
    )

    transitions = result["transitions"]

    assert len(transitions) == 2

    assert transitions[
        "successor_share_pct"
    ].tolist() == pytest.approx([
        100 * 120 / 180,
        100 * 120 / 180,
    ])


def test_lifecycle_review_queue(workspace):

    master, history = workspace

    result = ProductIntelligenceEngine().run(

        master,

        history,

        "2026-10-01",

        master_contracts_confirmed=True,
    )

    queue = result["review_queue"]

    assert queue[
        "signal"
    ].eq("approaching_eol").sum() == 2

    assert queue[
        "signal"
    ].eq("declining_demand").sum() == 2


def test_provisional_metadata_preserved(
    workspace,
):

    master, history = workspace

    result = ProductIntelligenceEngine().run(

        master,

        history,

        "2026-10-01",
    )

    assert result["summary"][
        "verified_master_products"
    ] == 0

    assert result["lifecycle"][
        "lifecycle_stage"
    ].eq("unknown").all()


def test_no_automatic_actions(workspace):

    master, history = workspace

    result = ProductIntelligenceEngine().run(

        master,

        history,

        "2026-10-01",
    )

    assert not result["summary"][
        "production_ready"
    ]

    assert not result["summary"][
        "automatic_actions"
    ]

    assert not result["review_queue"][
        "automatic_action"
    ].any()


def test_engine_input_immutable(workspace):

    master, history = workspace

    original_master = master.copy(
        deep=True
    )

    original_history = history.copy(
        deep=True
    )

    ProductIntelligenceEngine().run(

        master,

        history,

        "2026-10-01",
    )

    pd.testing.assert_frame_equal(
        master,
        original_master,
    )

    pd.testing.assert_frame_equal(
        history,
        original_history,
    )


def test_product_intelligence_smoke(
    workspace,
):

    master, history = workspace

    result = ProductIntelligenceEngine().run(

        master,

        history,

        "2026-10-01",

        master_contracts_confirmed=True,
    )

    print("\nPRODUCT INTELLIGENCE SUMMARY")

    print(result["summary"])

    print("\nLIFECYCLE CLASSIFICATION")

    print(
        result["lifecycle"].to_string(
            index=False
        )
    )

    print("\nDEMAND BEHAVIOR")

    columns = [

        "SKU_ID",

        "Region",

        "lifecycle_stage",

        "demand_behavior",

        "yoy_growth_pct",

        "comparison_coverage",
    ]

    print(

        result["portfolio"][columns]
        .to_string(index=False)
    )

    print("\nPRODUCT TRANSITIONS")

    print(

        result["transitions"]
        .round(4)
        .to_string(index=False)
    )

    print("\nSTOCKOUT SUMMARY")

    print(
        result["stockouts"]["summary"]
    )

    print("\nOPERATIONAL REVIEW QUEUE")

    print(

        result["review_queue"]
        .to_string(index=False)
    )

    assert result["summary"][
        "represented_series"
    ] == 4

    print(

        "\nPRODUCT INTELLIGENCE SMOKE TEST PASSED"
    )
