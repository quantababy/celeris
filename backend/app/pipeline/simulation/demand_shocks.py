
import numpy as np
import pandas as pd

from app.pipeline.reconciliation.contracts import (
    prepare_bottom_forecasts,
)


class DemandShockEngine:

    def __init__(self, config=None):

        self.config = config or {}

        limits = self.config.get(
            "limits", {}
        )

        execution = self.config.get(
            "execution", {}
        )

        self.maximum_rows = limits.get(
            "maximum_forecast_rows", 100000
        )

        self.maximum_shocks = limits.get(
            "maximum_shocks", 10
        )

        self.minimum_shock = limits.get(
            "minimum_shock_pct", -100
        )

        self.maximum_shock = limits.get(
            "maximum_shock_pct", 200
        )

        self.maximum_multiplier = limits.get(
            "maximum_combined_multiplier", 5.0
        )

        self.allow_overlap = execution.get(
            "allow_overlapping_shocks", False
        )

        self.reject_unmatched = execution.get(
            "reject_unmatched_shocks", True
        )

    @staticmethod
    def scope_mask(frame, scope):

        mask = pd.Series(
            True,
            index=frame.index,
        )

        for column, value in [
            ("SKU_ID", scope.sku),
            ("Region", scope.region),
            ("Product_Family", scope.family),
        ]:

            if value is not None:

                mask &= (
                    frame[column]
                    .eq(value)
                    .fillna(False)
                )

        if scope.start is not None:

            mask &= frame["Target_Date"].ge(
                pd.Timestamp(scope.start)
            )

        if scope.end is not None:

            mask &= frame["Target_Date"].le(
                pd.Timestamp(scope.end)
            )

        return mask

    def apply(self, baseline, request):

        if len(baseline) > self.maximum_rows:

            raise ValueError(
                "Baseline exceeds scenario row limit"
            )

        if len(request.shocks) > self.maximum_shocks:

            raise ValueError(
                "Too many scenario assumptions"
            )

        frame = prepare_bottom_forecasts(
            baseline,
            require_complete=False,
        ).reset_index(drop=True)

        if frame["Origin"].nunique() != 1:

            raise ValueError(
                "Scenario requires one forecast origin"
            )

        result = frame.copy(deep=True)

        result["Baseline_Units"] = (
            frame["Point_Forecast"]
        )

        result["Scenario_Multiplier"] = 1.0

        result["Shock_Count"] = 0

        applied = [
            [] for _ in range(len(result))
        ]

        fixed = (
            result["Lifecycle_Fixed_Zero"]
            .fillna(False)
            .astype(bool)

            if "Lifecycle_Fixed_Zero" in result

            else pd.Series(
                False,
                index=result.index,
            )
        )

        if not result.loc[
            fixed,
            "Baseline_Units",
        ].eq(0).all():

            raise ValueError(
                "Invalid baseline structural zero"
            )

        shock_reports = []

        for shock in request.shocks:

            if not (
                self.minimum_shock
                <= shock.percentage
                <= self.maximum_shock
            ):

                raise ValueError(
                    "Shock outside configured bounds"
                )

            matched = self.scope_mask(
                result,
                shock.scope,
            )

            effective = matched & ~fixed

            if (
                not effective.any()
                and self.reject_unmatched
            ):

                raise ValueError(
                    f"No eligible rows for shock "
                    f"{shock.shock_id}"
                )

            overlap = (
                effective
                & result["Shock_Count"].gt(0)
            )

            if (
                overlap.any()

                and not (
                    self.allow_overlap
                    and request.allow_overlap
                )
            ):

                raise ValueError(
                    "Overlapping assumptions rejected"
                )

            multiplier = (
                1 + shock.percentage / 100
            )

            result.loc[
                effective,
                "Scenario_Multiplier",
            ] *= multiplier

            result.loc[
                effective,
                "Shock_Count",
            ] += 1

            for position in result.index[
                effective
            ]:

                applied[position].append(
                    shock.shock_id
                )

            shock_reports.append({
                "shock_id": shock.shock_id,

                "matched_rows": int(
                    matched.sum()
                ),

                "affected_rows": int(
                    effective.sum()
                ),

                "protected_rows": int(
                    (matched & fixed).sum()
                ),

                "percentage":
                    shock.percentage,
            })

        multipliers = result[
            "Scenario_Multiplier"
        ].to_numpy(dtype=float)

        if (
            not np.isfinite(multipliers).all()
            or (multipliers < 0).any()
            or (
                multipliers
                > self.maximum_multiplier
            ).any()
        ):

            raise ValueError(
                "Invalid combined scenario multiplier"
            )

        result["Applied_Shocks"] = applied

        result["Scenario_Units"] = (
            result["Baseline_Units"]
            * result["Scenario_Multiplier"]
        )

        result["Delta_Units"] = (
            result["Scenario_Units"]
            - result["Baseline_Units"]
        )

        result["Delta_Pct"] = (
            result["Delta_Units"]
            / result["Baseline_Units"].where(
                result["Baseline_Units"].gt(0)
            )
            * 100
        )

        # Scaled marginal scenarios are NOT
        # newly calibrated prediction intervals.

        for quantile in [
            "P10",
            "P50",
            "P90",
        ]:

            result[f"Scenario_{quantile}"] = (
                result[quantile]
                * result["Scenario_Multiplier"]
            )

        result["Scenario_Interval_Status"] = (
            np.where(
                result["Scenario_Multiplier"].eq(1),
                "baseline_unchanged",
                "scaled_uncalibrated_scenario",
            )
        )

        result["Scenario_Method"] = (
            "planner_assumption"
        )

        result["Scenario_Zero_Probability"] = (
            np.nan
        )

        result.loc[
            fixed,
            "Scenario_Zero_Probability",
        ] = 1.0

        values = result[
            "Scenario_Units"
        ].to_numpy(
            dtype=float,
            na_value=np.nan,
        )

        if (
            np.isinf(values).any()
            or (values < 0).any()
        ):

            raise ValueError(
                "Invalid scenario demand"
            )

        return result, shock_reports
