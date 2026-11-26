
import pytest

from app.pipeline.procurement.contracts import (
    SupplierPolicy,
    SafetyStockPolicy,
)

from app.pipeline.procurement.safety_stock import (
    calculate_safety_stock,
)

from app.pipeline.procurement.reorder_policy import (
    evaluate_reorder_policy,
)

from app.pipeline.procurement.order_quantity import (
    constrain_order,
)


def supplier(**changes):

    return SupplierPolicy(**{

        "lead_time_days": 20,

        "review_days": 10,

        "minimum_order_quantity": 500,

        "pack_size": 100,

        **changes,
    })


def manual():

    return SafetyStockPolicy(

        method="manual",

        manual_units=300,

        evidence_reference="Synthetic assumption",
    )


def normal(**changes):

    return SafetyStockPolicy(**{

        "method": "normal_daily_error",

        "daily_error_std": 10,

        "service_level": 0.95,

        "error_observations": 100,

        "evidence_reference": "Synthetic daily errors",

        **changes,
    })


def test_manual_safety_stock():

    assert calculate_safety_stock(

        manual(),

        20,

    )["units"] == 300


def test_statistical_safety_stock():

    assert calculate_safety_stock(

        normal(),

        25,

    )["units"] == 83


def test_insufficient_error_samples():

    with pytest.raises(ValueError):

        calculate_safety_stock(

            normal(error_observations=5),

            20,
        )


def test_safety_stock_horizon_scaling():

    short = calculate_safety_stock(

        normal(),

        10,
    )

    long = calculate_safety_stock(

        normal(),

        30,
    )

    assert long["units"] > short["units"]


def test_no_verified_service_level():

    result = calculate_safety_stock(

        normal(),

        20,
    )

    assert not result["service_level_verified"]


def test_reorder_policy():

    result = evaluate_reorder_policy(

        1500,

        3000,

        5000,

        300,

        300,
    )

    assert result["reorder_point"] == 3300

    assert result["target_inventory"] == 5300

    assert result["raw_order_quantity"] == 3800


def test_reorder_at_threshold():

    result = evaluate_reorder_policy(

        3300,

        3000,

        5000,

        300,

        300,
    )

    assert result["reorder_required"]

    assert result["raw_order_quantity"] == 2000


def test_above_threshold():

    result = evaluate_reorder_policy(

        3500,

        3000,

        5000,

        300,

        300,
    )

    assert not result["reorder_required"]

    assert result["raw_order_quantity"] == 0


def test_unknown_demand():

    result = evaluate_reorder_policy(

        1500,

        None,

        5000,

        300,

        300,
    )

    assert not result["available"]

    assert result["raw_order_quantity"] is None


def test_negative_inventory_position():

    result = evaluate_reorder_policy(

        -100,

        100,

        200,

        0,

        0,
    )

    assert result["raw_order_quantity"] == 300


def test_pack_rounding():

    result = constrain_order(

        1150,

        supplier(),
    )

    assert result["recommended_units"] == 1200

    assert result["rounding_excess_units"] == 50


def test_minimum_order():

    result = constrain_order(

        50,

        supplier(),
    )

    assert result["recommended_units"] == 500


def test_no_order_does_not_trigger_moq():

    result = constrain_order(

        0,

        supplier(),
    )

    assert result["recommended_units"] == 0


def test_capacity_constraint():

    result = constrain_order(

        1150,

        supplier(
            maximum_order_quantity=1000
        ),
    )

    assert result["recommended_units"] == 1000

    assert result["unfulfilled_units"] == 150

    assert result["status"] == "capacity_constrained"


def test_infeasible_pack_constraint():

    result = constrain_order(

        500,

        supplier(

            minimum_order_quantity=500,

            pack_size=600,

            maximum_order_quantity=550,
        ),
    )

    assert not result["available"]

    assert result["recommended_units"] is None


def test_order_cost():

    result = constrain_order(

        1150,

        supplier(

            unit_cost=50,

            currency="INR",
        ),
    )

    assert result["estimated_cost"] == 60000

    assert result["currency"] == "INR"


def test_unknown_order_cost():

    result = constrain_order(

        1150,

        supplier(),
    )

    assert result["estimated_cost"] is None


def test_unavailable_requirement():

    result = constrain_order(

        None,

        supplier(),
    )

    assert not result["available"]

    assert result["recommended_units"] is None
