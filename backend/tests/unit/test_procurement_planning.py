
import pytest

from app.pipeline.procurement.planning_contracts import (
    DemandSource,
    ProcurementPlanRequest,
)

from app.pipeline.procurement.inventory_source import (
    InventorySourceAdapter,
)

from app.pipeline.procurement.comparison import (
    compare_procurement,
    difference,
    relative_difference,
)


def record():

    return {

        "inventory": {

            "sku": "A",

            "region": "India",

            "as_of": "2026-11-21",

            "on_hand": 1200,

            "on_order": 400,

            "backorders": 100,
        },

        "supplier": {

            "lead_time_days": 20,

            "review_days": 10,

            "minimum_order_quantity": 500,

            "pack_size": 100,
        },

        "safety_stock": {

            "method": "manual",

            "manual_units": 300,

            "evidence_reference":
                "Synthetic assumption",
        },
    }


def request(**changes):

    return ProcurementPlanRequest(**{

        "name": "Inventory plan",

        "planning_date": "2026-11-21",

        "source": {

            "kind": "baseline",

            "baseline_run_id": "baseline",
        },

        "records": [record()],

        "input_reference":
            "Synthetic inventory snapshot",

        "allow_provisional": True,

        **changes,
    })


def test_valid_request():

    assert len(request().records) == 1


def test_baseline_scenario_id_rejected():

    with pytest.raises(ValueError):

        DemandSource(

            kind="baseline",

            baseline_run_id="baseline",

            scenario_id="invalid",
        )


def test_missing_scenario_id():

    with pytest.raises(ValueError):

        DemandSource(

            kind="direct_scenario",

            baseline_run_id="baseline",
        )


def test_invalid_scenario_id():

    with pytest.raises(ValueError):

        DemandSource(

            kind="macro_scenario",

            baseline_run_id="baseline",

            scenario_id="../invalid",
        )


def test_duplicate_inventory_keys():

    with pytest.raises(ValueError):

        request(
            records=[
                record(),
                record(),
            ]
        )


def test_snapshot_date_mismatch():

    with pytest.raises(ValueError):

        request(

            planning_date="2026-11-22"
        )


def test_manual_input_metadata():

    result = InventorySourceAdapter().prepare(
        request()
    )

    assert result["metadata"][
        "record_count"
    ] == 1

    assert not result["metadata"][
        "operational_inputs_verified"
    ]


def test_manual_inputs_disabled():

    adapter = InventorySourceAdapter({

        "planning": {

            "allow_manual_inventory_inputs":
                False,
        },
    })

    with pytest.raises(ValueError):

        adapter.prepare(request())


def test_missing_difference():

    assert difference(None, 10) is None


def test_zero_baseline_percentage():

    assert relative_difference(
        0, 100
    ) is None


def result(
    units,
    cost=None,
    priority="normal",
    status="within_policy",
):

    return {

        "items": [{

            "sku": "A",

            "region": "India",

            "as_of": "2026-11-21",

            "order": {

                "recommended_units":
                    units,

                "estimated_cost":
                    cost,

                "currency":
                    "INR",
            },

            "policy": {

                "reorder_point":
                    3300,
            },

            "risk": {

                "priority":
                    priority,

                "status":
                    status,
            },
        }],
    }


def test_order_comparison():

    output = compare_procurement(

        result(3800, 190000),

        result(4800, 240000),
    )

    assert output["summary"][
        "complete_delta_order_units"
    ] == 1000

    assert output["summary"][
        "known_delta_cost_by_currency"
    ]["INR"] == 50000


def test_unknown_comparison():

    output = compare_procurement(

        result(3800),

        result(None),
    )

    assert output["summary"][
        "complete_delta_order_units"
    ] is None

    assert output["summary"][
        "unknown_comparisons"
    ] == 1


def test_risk_migration():

    output = compare_procurement(

        result(0),

        result(

            500,

            priority="high",

            status="physical_stock_exposure",
        ),
    )

    assert output["summary"][
        "risk_changed_records"
    ] == 1


def test_mismatched_comparison_keys():

    modified = result(100)

    modified["items"][0]["sku"] = "B"

    with pytest.raises(ValueError):

        compare_procurement(

            result(100),

            modified,
        )
