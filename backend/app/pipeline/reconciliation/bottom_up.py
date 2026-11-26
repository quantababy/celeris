
import numpy as np
import pandas as pd

from app.pipeline.reconciliation.contracts import (
    prepare_bottom_forecasts,
)

from app.pipeline.reconciliation.hierarchy import (
    build_hierarchy,
)


class BottomUpReconciler:

    def aggregate(
        self,
        forecasts,
        include_scenarios=False,
    ):

        frame = prepare_bottom_forecasts(
            forecasts,
            require_complete=False,
        )

        outputs = []

        grouped = frame.groupby(
            [
                "Origin",
                "Target_Date",
                "Horizon",
            ],
            sort=True,
        )

        for (
            origin,
            target,
            horizon,
        ), group in grouped:

            hierarchy = build_hierarchy(
                group
            )

            aligned = hierarchy.bottom.merge(
                group,

                on=[
                    "SKU_ID",
                    "Region",
                    "Product_Family",
                ],

                how="left",
                validate="one_to_one",
            )

            result = hierarchy.nodes.copy()

            result["Origin"] = origin

            result["Target_Date"] = target

            result["Horizon"] = horizon

            columns = {
                "Point_Forecast":
                    "Point_Forecast",
            }

            if include_scenarios:

                columns.update({
                    "P10": "Scenario_Low",
                    "P50": "Scenario_Median",
                    "P90": "Scenario_High",
                })

            membership = np.asarray(
                hierarchy.matrix.sum(axis=1)
            ).ravel()

            result["Bottom_Series_Count"] = (
                membership.astype(int)
            )

            for source, target_column in (
                columns.items()
            ):

                values = aligned[source].to_numpy(
                    dtype=float,
                    na_value=np.nan,
                )

                available = np.isfinite(
                    values
                )

                counts = hierarchy.matrix @ (
                    available.astype(float)
                )

                totals = hierarchy.matrix @ (
                    np.where(
                        available,
                        values,
                        0.0,
                    )
                )

                totals[
                    counts != membership
                ] = np.nan

                result[target_column] = (
                    totals
                )

                if source == "Point_Forecast":

                    result[
                        "Available_Series_Count"
                    ] = counts.astype(int)

                    result["Coverage"] = (
                        counts / membership
                    )

            result["Reconciliation_Method"] = (
                "bottom_up"
            )

            result["Uncertainty_Method"] = (
                "summed_marginal_scenarios"

                if include_scenarios

                else "not_estimated"
            )

            outputs.append(result)

        return pd.concat(
            outputs,
            ignore_index=True,
        )
