
import pandas as pd

from app.pipeline.simulation.comparison import (
    summarize_impact,
)


SENSITIVITY_COLUMNS = [
    "shock_id",
    "name",
    "percentage",
    "marginal_impact_units",
    "marginal_impact_pct",
    "absolute_impact_units",
]


def sensitivity_analysis(
    engine,
    baseline,
    request,
    full_scenario,
    maximum_assumptions=10,
):

    if len(request.shocks) > maximum_assumptions:

        raise ValueError(
            "Sensitivity assumption limit exceeded"
        )

    full = summarize_impact(
        full_scenario
    )

    records = []

    for shock in request.shocks:

        reduced = request.model_copy(
            update={
                "shocks": [
                    item

                    for item in request.shocks

                    if item.shock_id
                    != shock.shock_id
                ]
            }
        )

        comparison, _ = engine.apply(
            baseline,
            reduced,
        )

        without = summarize_impact(
            comparison
        )

        complete = (
            full["scenario_units"] is not None

            and without["scenario_units"]
            is not None
        )

        impact = (
            full["scenario_units"]
            - without["scenario_units"]

            if complete

            else None
        )

        baseline_units = full[
            "baseline_units"
        ]

        records.append({
            "shock_id": shock.shock_id,

            "name": shock.name,

            "percentage": shock.percentage,

            "marginal_impact_units":
                impact,

            "marginal_impact_pct": (
                impact / baseline_units * 100

                if impact is not None
                and baseline_units is not None
                and baseline_units > 0

                else None
            ),

            "absolute_impact_units": (
                abs(impact)
                if impact is not None
                else None
            ),
        })

    result = pd.DataFrame(
        records,
        columns=SENSITIVITY_COLUMNS,
    )

    return result.sort_values(
        [
            "absolute_impact_units",
            "shock_id",
        ],

        ascending=[
            False,
            True,
        ],

        na_position="last",
    ).reset_index(drop=True)
