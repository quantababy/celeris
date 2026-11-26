
import pytest

from app.pipeline.procurement.contracts import (
    InventoryPosition,
    SupplierPolicy,
    SafetyStockPolicy,
)


def inventory(**changes):

    return InventoryPosition(**{

        "sku": "A",

        "region": "India",

        "as_of": "2026-11-21",

        "on_hand": 1200,

        "on_order": 400,

        "backorders": 100,

        **changes,
    })


def supplier(**changes):

    return SupplierPolicy(**{

        "lead_time_days": 20,

        "review_days": 10,

        "minimum_order_quantity": 500,

        "pack_size": 100,

        **changes,
    })


def test_inventory_position():

    assert inventory().inventory_position == 1500


def test_negative_inventory_position():

    assert inventory(

        on_hand=0,

        on_order=0,

        backorders=100,

    ).inventory_position == -100


def test_negative_stock_rejected():

    with pytest.raises(ValueError):

        inventory(on_hand=-1)


def test_blank_sku_rejected():

    with pytest.raises(ValueError):

        inventory(sku="   ")


def test_invalid_lead_time():

    with pytest.raises(ValueError):

        supplier(lead_time_days=0)


def test_invalid_pack_size():

    with pytest.raises(ValueError):

        supplier(pack_size=0)


def test_invalid_order_limits():

    with pytest.raises(ValueError):

        supplier(

            maximum_order_quantity=400,
        )


def test_cost_currency_required():

    with pytest.raises(ValueError):

        supplier(unit_cost=100)


def test_valid_cost_contract():

    result = supplier(

        unit_cost=100,

        currency="INR",
    )

    assert result.currency == "INR"


def test_manual_safety_stock():

    result = SafetyStockPolicy(

        method="manual",

        manual_units=300,

        evidence_reference="Planner assumption",
    )

    assert result.manual_units == 300


def test_manual_stock_required():

    with pytest.raises(ValueError):

        SafetyStockPolicy(

            method="manual",

            evidence_reference="Planner assumption",
        )


def test_normal_method_evidence_required():

    with pytest.raises(ValueError):

        SafetyStockPolicy(

            method="normal_daily_error",

            service_level=0.95,

            evidence_reference="Error sample",
        )


def test_ambiguous_safety_policy():

    with pytest.raises(ValueError):

        SafetyStockPolicy(

            method="manual",

            manual_units=300,

            service_level=0.95,

            evidence_reference="Planner assumption",
        )


def test_invalid_service_level():

    with pytest.raises(ValueError):

        SafetyStockPolicy(

            method="normal_daily_error",

            service_level=1.0,

            daily_error_std=10,

            error_observations=100,

            evidence_reference="Error sample",
        )
