
import math

import pandas as pd

from app.pipeline.anomalies.statistical import (
    prepare_grid,
)

from app.pipeline.anomalies.stockouts import (
    KEYS,
)


class DemandReconstructor:

    def __init__(
        self,
        contracts_confirmed: bool = False,
        require_shipment_reconciliation: bool = True,
        allow_missing_observed_shipments: bool = False,
        absolute_tolerance: float = 0.01,
        relative_tolerance: float = 0.005,
        observed_confidence: float = 1.0,
        accounting_confidence: float = 1.0,
    ):

        self.contracts_confirmed = contracts_confirmed

        self.require_reconciliation = (
            require_shipment_reconciliation
        )

        self.allow_missing = (
            allow_missing_observed_shipments
        )

        self.atol = absolute_tolerance
        self.rtol = relative_tolerance

        self.observed_confidence = (
            observed_confidence
        )

        self.accounting_confidence = (
            accounting_confidence
        )

    def close(self, a, b) -> bool:

        return math.isclose(
            float(a),
            float(b),
            abs_tol=self.atol,
            rel_tol=self.rtol,
        )

    @staticmethod
    def valid_number(value) -> bool:

        try:

            value = float(value)

        except (ValueError, TypeError):

            return False

        return (
            math.isfinite(value)
            and value >= 0
        )

    def evaluate(
        self,
        row,
    ) -> dict:

        observed = row.get(
            "Units_Observed"
        )

        status = row.get("row_status")

        accounting_status = row.get(
            "stockout_accounting_status"
        )

        has_accounting = pd.notna(
            accounting_status
        )

        result = {
            "Demand_Unconstrained": None,
            "Demand_Adjustment": None,
            "demand_method": "unknown",
            "demand_confidence": None,
            "reconstruction_issue": None,
            "demand_is_adjusted": False,
        }

        if status == "structural":

            result["demand_method"] = (
                "structural"
            )

            if has_accounting:

                result["reconstruction_issue"] = (
                    "Stockout evidence exists outside "
                    "the trusted product lifecycle"
                )

            return result

        valid_observed = (
            status in {"observed", "true_zero"}
            and self.valid_number(observed)
        )

        if not has_accounting:

            if valid_observed:

                result.update({
                    "Demand_Unconstrained": float(
                        observed
                    ),
                    "Demand_Adjustment": 0.0,
                    "demand_method": (
                        "observed_proxy"
                        if status == "observed"
                        else "inferred_zero"
                    ),
                    "demand_confidence": (
                        self.observed_confidence
                        if status == "observed"
                        else None
                    ),
                })

            return result

        if accounting_status != "valid":

            result["reconstruction_issue"] = (
                "Invalid stockout accounting"
            )

            return result

        if not self.contracts_confirmed:

            result["reconstruction_issue"] = (
                "Stockout contract is unverified"
            )

            return result

        shipped = row.get("stockout_shipped")

        requested = row.get(
            "requested_demand"
        )

        if not (
            self.valid_number(shipped)
            and self.valid_number(requested)
        ):

            result["reconstruction_issue"] = (
                "Invalid reconstructed values"
            )

            return result

        if not valid_observed:

            if not self.allow_missing:

                result["reconstruction_issue"] = (
                    "Observed shipments unavailable"
                )

                return result

            result.update({
                "Demand_Unconstrained": float(
                    requested
                ),

                "demand_method": (
                    "accounting_only"
                ),

                "demand_confidence": None,

                "demand_is_adjusted": True,
            })

            return result

        if (
            self.require_reconciliation
            and not self.close(
                observed,
                shipped,
            )
        ):

            result["reconstruction_issue"] = (
                "Sales and stockout shipments "
                "do not reconcile"
            )

            return result

        adjustment = (
            float(requested)
            - float(observed)
        )

        result.update({
            "Demand_Unconstrained": float(
                requested
            ),

            "Demand_Adjustment": adjustment,

            "demand_method": (
                "stockout_accounting"
            ),

            "demand_confidence": (
                self.accounting_confidence
                if self.close(observed, shipped)
                else None
            ),

            "demand_is_adjusted": (
                abs(adjustment) > self.atol
            ),
        })

        return result

    def reconstruct(
        self,
        grid: pd.DataFrame,
        stockouts: pd.DataFrame,
    ) -> pd.DataFrame:

        prepared = prepare_grid(
            grid
        ).drop(columns="_eligible")

        accounting = stockouts.copy(deep=True)

        accounting["Date"] = pd.to_datetime(
            accounting["Date"],
            errors="raise",
        )

        if accounting.duplicated(KEYS).any():

            raise ValueError(
                "Duplicate stockout accounting keys"
            )

        merged = prepared.merge(
            accounting,
            on=KEYS,
            how="outer",
            validate="one_to_one",
            indicator=True,
        )

        unmatched = merged["_merge"].eq(
            "right_only"
        )

        if unmatched.any():

            raise ValueError(
                f"{int(unmatched.sum())} stockout "
                "records are outside the demand grid"
            )

        merged = merged.drop(
            columns="_merge"
        )

        records = [
            self.evaluate(row)
            for _, row in merged.iterrows()
        ]

        columns = list(
            self.evaluate({}).keys()
        )

        reconstructed = pd.DataFrame(
            records,
            columns=columns,
            index=merged.index,
        )

        result = pd.concat(
            [
                merged,
                reconstructed,
            ],
            axis=1,
        )

        for column in (
            "Demand_Unconstrained",
            "Demand_Adjustment",
            "demand_confidence",
        ):

            result[column] = pd.array(
                result[column],
                dtype="Float64",
            )

        return result.sort_values(
            ["SKU_ID", "Region", "Date"]
        ).reset_index(drop=True)
