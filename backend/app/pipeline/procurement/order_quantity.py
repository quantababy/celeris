
import math


MAX_UNITS = 2147483647


def constrain_order(
    required_units,
    supplier,
    system_maximum=MAX_UNITS,
):

    if required_units is None:

        return {

            "available": False,

            "recommended_units": None,

            "unfulfilled_units": None,

            "estimated_cost": None,

            "currency": supplier.currency,

            "status": "unavailable",
        }

    if (
        not math.isfinite(required_units)

        or required_units < 0
    ):

        raise ValueError(
            "Invalid requested order quantity"
        )

    required = math.ceil(
        required_units
    )

    pack = supplier.pack_size

    minimum = (
        supplier.minimum_order_quantity
    )

    cap = min(

        system_maximum,

        supplier.maximum_order_quantity

        if supplier.maximum_order_quantity
        is not None

        else system_maximum,
    )

    if required == 0:

        return {

            "available": True,

            "required_units": 0,

            "recommended_units": 0,

            "unfulfilled_units": 0,

            "rounding_excess_units": 0,

            "minimum_feasible_order": (
                max(pack, math.ceil(minimum / pack) * pack)
            ),

            "maximum_feasible_order": (
                cap // pack * pack
            ),

            "estimated_cost": (
                0.0

                if supplier.unit_cost is not None

                else None
            ),

            "currency": supplier.currency,

            "status": "no_order_required",
        }

    minimum_feasible = max(

        pack,

        math.ceil(minimum / pack) * pack,
    )

    maximum_feasible = (
        cap // pack * pack
    )

    if maximum_feasible < minimum_feasible:

        return {

            "available": False,

            "required_units": required,

            "recommended_units": None,

            "unfulfilled_units": required,

            "rounding_excess_units": None,

            "minimum_feasible_order":
                minimum_feasible,

            "maximum_feasible_order":
                maximum_feasible,

            "estimated_cost": None,

            "currency": supplier.currency,

            "status":
                "infeasible_supplier_constraints",
        }

    desired = max(

        minimum_feasible,

        math.ceil(required / pack) * pack,
    )

    recommended = min(

        desired,

        maximum_feasible,
    )

    unfulfilled = max(

        0,

        required - recommended,
    )

    excess = max(

        0,

        recommended - required,
    )

    return {

        "available": True,

        "required_units": required,

        "recommended_units":
            recommended,

        "unfulfilled_units":
            unfulfilled,

        "rounding_excess_units":
            excess,

        "minimum_feasible_order":
            minimum_feasible,

        "maximum_feasible_order":
            maximum_feasible,

        "estimated_cost": (

            recommended * supplier.unit_cost

            if supplier.unit_cost is not None

            else None
        ),

        "currency": supplier.currency,

        "status": (

            "capacity_constrained"

            if unfulfilled > 0

            else "feasible"
        ),
    }
