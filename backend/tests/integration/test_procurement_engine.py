
import pandas as pd
import pytest

from app.pipeline.procurement.engine import (
    ProcurementEngine,
)


@pytest.fixture
def forecasts():

    return pd.DataFrame({

        "Target_Date": pd.to_datetime([

            "2026-11-01",

            "2026-12-01",

            "2027-01-01",
        ]),

        "SKU_ID": "A",

        "Region": "India",

        "Point_Forecast": [

            3000.0,

            6200.0,

            3100.0,
        ],
    })


def request(
    inventory=None,
    supplier=None,
    safety=None,
):

    return {

        "inventory": {

            "sku": "A",

            "region": "India",

            "as_of": "2026-11-21",

            "on_hand": 1200,

            "on_order": 400,

            "backorders": 100,

            **(inventory or {}),
        },

        "supplier": {

            "lead_time_days": 20,

            "review_days": 10,

            "minimum_order_quantity": 500,

            "pack_size": 100,

            "unit_cost": 50,

            "currency": "INR",

            **(supplier or {}),
        },

        "safety_stock": {

            "method": "manual",

            "manual_units": 300,

            "evidence_reference":
                "Synthetic planning assumption",

            **(safety or {}),
        },
    }


def test_complete_procurement(forecasts):

    result = ProcurementEngine(
        forecasts
    ).run(
        request()
    )

    assert result["lead_time_demand"][
        "demand_units"
    ] == 3000

    assert result["coverage_demand"][
        "demand_units"
    ] == 5000

    assert result["policy"][
        "inventory_position"
    ] == 1500

    assert result["policy"][
        "reorder_point"
    ] == 3300

    assert result["policy"][
        "target_inventory"
    ] == 5300

    assert result["order"][
        "recommended_units"
    ] == 3800


def test_procurement_cost(forecasts):

    result = ProcurementEngine(
        forecasts
    ).run(
        request()
    )

    assert result["order"][
        "estimated_cost"
    ] == 190000


def test_existing_backorders(forecasts):

    result = ProcurementEngine(
        forecasts
    ).run(
        request()
    )

    assert result["risk"][
        "priority"
    ] == "high"

    assert result["risk"][
        "status"
    ] == "existing_backorders"


def test_physical_exposure(forecasts):

    result = ProcurementEngine(
        forecasts
    ).run(

        request(

            inventory={

                "backorders": 0,

                "on_order": 10000,
            }
        )
    )

    assert result["order"][
        "recommended_units"
    ] == 0

    assert result["risk"][
        "lead_time_stock_gap"
    ] == 1800

    assert result["risk"][
        "status"
    ] == "physical_stock_exposure"


def test_excess_inventory(forecasts):

    result = ProcurementEngine(
        forecasts
    ).run(

        request(

            inventory={

                "on_hand": 10000,

                "on_order": 0,

                "backorders": 0,
            }
        )
    )

    assert result["risk"][
        "excess_inventory_position"
    ] == 4700

    assert result["order"][
        "recommended_units"
    ] == 0


def test_capacity_constrained(forecasts):

    result = ProcurementEngine(
        forecasts
    ).run(

        request(

            supplier={

                "maximum_order_quantity":
                    2000,
            }
        )
    )

    assert result["order"][
        "recommended_units"
    ] == 2000

    assert result["order"][
        "unfulfilled_units"
    ] == 1800


def test_missing_forecast_horizon(forecasts):

    result = ProcurementEngine(
        forecasts
    ).run(

        request(

            inventory={

                "as_of": "2027-01-21",
            }
        )
    )

    assert not result["policy"][
        "available"
    ]

    assert result["order"][
        "recommended_units"
    ] is None

    assert result["risk"][
        "status"
    ] == "insufficient_data"


def test_duplicate_inventory_rejected(forecasts):

    with pytest.raises(ValueError):

        ProcurementEngine(
            forecasts
        ).batch([

            request(),

            request(),
        ])


def test_batch_unknown_preserved(forecasts):

    result = ProcurementEngine(
        forecasts
    ).batch([

        request(),

        request(

            inventory={

                "sku": "UNKNOWN",
            }
        ),
    ])

    summary = result["summary"]

    assert summary["known_recommended_units"] == 3800

    assert summary["complete_recommended_units"] is None

    assert summary["unavailable_recommendations"] == 1


def test_batch_currency_separation(forecasts):

    result = ProcurementEngine(
        forecasts
    ).batch([

        request(),

        request(

            inventory={

                "as_of": "2026-11-22",
            },

            supplier={

                "currency": "USD",

                "unit_cost": 2,
            },
        ),
    ])

    costs = result["summary"][
        "known_estimated_cost_by_currency"
    ]

    assert set(costs) == {
        "INR", "USD"
    }


def test_no_automatic_order(forecasts):

    result = ProcurementEngine(
        forecasts
    ).run(
        request()
    )

    assert not result["production_ready"]

    assert not result["automatic_purchase_order"]

    assert result["risk"][
        "stockout_probability"
    ] is None


def test_procurement_smoke(forecasts):

    result = ProcurementEngine(
        forecasts
    ).run(
        request()
    )

    print("\nINVENTORY POSITION")

    print(
        result["policy"][
            "inventory_position"
        ]
    )

    print("\nLEAD-TIME DEMAND")

    print(
        result["lead_time_demand"]
    )

    print("\nREPLENISHMENT POLICY")

    print(
        result["policy"]
    )

    print("\nSUPPLIER-CONSTRAINED ORDER")

    print(
        result["order"]
    )

    print("\nINVENTORY RISK")

    print(
        result["risk"]
    )

    assert result["order"][
        "recommended_units"
    ] == 3800

    print("\nPROCUREMENT ENGINE SMOKE TEST PASSED")
