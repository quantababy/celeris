
def evaluate_inventory_risk(
    inventory,
    demand,
    policy,
    order,
):

    position = inventory.inventory_position

    physical_available = (

        inventory.on_hand

        - inventory.backorders
    )

    if not policy["available"]:

        return {

            "status": "insufficient_data",

            "priority": "unclassified",

            "physical_inventory": inventory.on_hand,

            "inventory_position": position,

            "lead_time_stock_gap": None,

            "reorder_point_gap": None,

            "excess_inventory_position": None,

            "projected_position_after_order": None,

            "stockout_probability": None,
        }

    lead_units = demand["demand_units"]

    physical_gap = max(

        0.0,

        lead_units - physical_available,
    )

    reorder_gap = max(

        0,

        policy["reorder_point"] - position,
    )

    excess = max(

        0,

        position - policy["target_inventory"],
    )

    recommended = order[
        "recommended_units"
    ]

    projected_position = (

        position + recommended

        if recommended is not None

        else None
    )

    flags = []

    if inventory.backorders > 0:

        flags.append(
            "existing_backorders"
        )

    if physical_gap > 0:

        flags.append(
            "lead_time_physical_stock_exposure"
        )

    if policy["reorder_required"]:

        flags.append(
            "reorder_required"
        )

    if excess > 0:

        flags.append(
            "above_inventory_target"
        )

    if order["status"] in {

        "capacity_constrained",

        "infeasible_supplier_constraints",
    }:

        flags.append(
            "supplier_constraint"
        )

    if inventory.backorders > 0:

        status = "existing_backorders"

        priority = "high"

    elif not order["available"]:

        status = "supplier_constraint"

        priority = "high"

    elif physical_gap > 0:

        status = "physical_stock_exposure"

        priority = "high"

    elif order["status"] == (
        "capacity_constrained"
    ):

        status = "capacity_constrained"

        priority = "high"

    elif policy["reorder_required"]:

        status = "replenishment_required"

        priority = "medium"

    elif excess > 0:

        status = "above_inventory_target"

        priority = "review"

    else:

        status = "within_policy"

        priority = "normal"

    return {

        "status": status,

        "priority": priority,

        "flags": flags,

        "physical_inventory":
            inventory.on_hand,

        "inventory_position":
            position,

        "lead_time_stock_gap":
            physical_gap,

        "reorder_point_gap":
            reorder_gap,

        "excess_inventory_position":
            excess,

        "projected_position_after_order":
            projected_position,

        "stockout_probability": None,

        "inbound_timing_verified": False,

        "physical_exposure_method":
            "excludes_undated_inbound_orders",
    }
