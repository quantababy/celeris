
import math


def evaluate_reorder_policy(
    inventory_position,
    lead_time_demand,
    coverage_demand,
    lead_time_safety_stock,
    coverage_safety_stock,
):

    if (
        lead_time_demand is None

        or coverage_demand is None
    ):

        return {

            "available": False,

            "reason":
                "Incomplete forecast coverage",

            "inventory_position":
                inventory_position,

            "reorder_point": None,

            "target_inventory": None,

            "reorder_required": None,

            "raw_order_quantity": None,
        }

    values = [

        lead_time_demand,

        coverage_demand,

        lead_time_safety_stock,

        coverage_safety_stock,
    ]

    if any(

        not math.isfinite(value)

        or value < 0

        for value in values
    ):

        raise ValueError(
            "Invalid inventory policy inputs"
        )

    if coverage_demand < lead_time_demand:

        raise ValueError(
            "Coverage demand below lead-time demand"
        )

    reorder_point = math.ceil(

        lead_time_demand

        + lead_time_safety_stock
    )

    target_inventory = max(

        reorder_point,

        math.ceil(

            coverage_demand

            + coverage_safety_stock
        ),
    )

    reorder_required = (

        inventory_position <= reorder_point

        and inventory_position < target_inventory
    )

    raw_order = (

        max(

            0,

            target_inventory
            - inventory_position,
        )

        if reorder_required

        else 0
    )

    return {

        "available": True,

        "inventory_position":
            inventory_position,

        "reorder_point":
            reorder_point,

        "target_inventory":
            target_inventory,

        "reorder_required":
            reorder_required,

        "raw_order_quantity":
            raw_order,

        "policy":
            "continuous_review_order_up_to",
    }
