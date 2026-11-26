
def difference(baseline, scenario):

    if baseline is None or scenario is None:

        return None

    return scenario - baseline


def relative_difference(
    baseline,
    scenario,
):

    delta = difference(

        baseline,

        scenario,
    )

    if (
        delta is None

        or baseline <= 0
    ):

        return None

    return delta / baseline * 100


def compare_procurement(
    baseline,
    scenario,
):

    def key(item):

        return (
            item["sku"],
            item["region"],
            item["as_of"],
        )

    expected = {

        key(item): item

        for item in baseline["items"]
    }

    updated = {

        key(item): item

        for item in scenario["items"]
    }

    if (

        len(expected)
        != len(baseline["items"])

        or len(updated)
        != len(scenario["items"])

        or expected.keys()
        != updated.keys()
    ):

        raise ValueError(
            "Procurement comparison key mismatch"
        )

    rows = []

    for identifier in sorted(expected):

        original = expected[identifier]

        modified = updated[identifier]

        original_order = original["order"]

        modified_order = modified["order"]

        old_units = original_order[
            "recommended_units"
        ]

        new_units = modified_order[
            "recommended_units"
        ]

        old_cost = original_order[
            "estimated_cost"
        ]

        new_cost = modified_order[
            "estimated_cost"
        ]

        currency = original_order[
            "currency"
        ]

        if currency != modified_order[
            "currency"
        ]:

            raise ValueError(
                "Procurement comparison currency mismatch"
            )

        old_risk = original["risk"]

        new_risk = modified["risk"]

        rows.append({

            "sku":
                identifier[0],

            "region":
                identifier[1],

            "as_of":
                identifier[2],

            "baseline_order_units":
                old_units,

            "scenario_order_units":
                new_units,

            "delta_order_units":
                difference(
                    old_units,
                    new_units,
                ),

            "delta_order_pct":
                relative_difference(
                    old_units,
                    new_units,
                ),

            "baseline_reorder_point":
                original["policy"][
                    "reorder_point"
                ],

            "scenario_reorder_point":
                modified["policy"][
                    "reorder_point"
                ],

            "baseline_cost":
                old_cost,

            "scenario_cost":
                new_cost,

            "delta_cost":
                difference(
                    old_cost,
                    new_cost,
                ),

            "currency":
                currency,

            "baseline_priority":
                old_risk["priority"],

            "scenario_priority":
                new_risk["priority"],

            "baseline_status":
                old_risk["status"],

            "scenario_status":
                new_risk["status"],

            "risk_changed":
                old_risk["status"]
                != new_risk["status"],
        })

    known = [

        row

        for row in rows

        if row["delta_order_units"]
        is not None
    ]

    currency_deltas = {}

    for row in known:

        if row["delta_cost"] is None:

            continue

        currency = row["currency"]

        currency_deltas[currency] = (

            currency_deltas.get(
                currency, 0.0
            )

            + row["delta_cost"]
        )

    known_delta = sum(

        row["delta_order_units"]

        for row in known
    )

    return {

        "summary": {

            "compared_records":
                len(rows),

            "known_comparisons":
                len(known),

            "unknown_comparisons":
                len(rows) - len(known),

            "known_delta_order_units":
                known_delta,

            "complete_delta_order_units": (

                known_delta

                if rows
                and len(known) == len(rows)

                else None
            ),

            "increased_order_records": sum(

                row["delta_order_units"] > 0

                for row in known
            ),

            "decreased_order_records": sum(

                row["delta_order_units"] < 0

                for row in known
            ),

            "risk_changed_records": sum(

                row["risk_changed"]

                for row in rows
            ),

            "known_delta_cost_by_currency":
                currency_deltas,
        },

        "items": rows,
    }
