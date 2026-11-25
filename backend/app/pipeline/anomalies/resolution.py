
import math

import pandas as pd

from app.pipeline.anomalies.taxonomy import (
    AnomalyType,
    Resolution,
    get_definition,
)


def flag(value) -> bool:

    return (
        pd.notna(value)
        and bool(value)
    )


def valid_number(value) -> bool:

    try:

        return math.isfinite(
            float(value)
        )

    except (TypeError, ValueError):

        return False


class AnomalyResolver:

    def __init__(
        self,
        minimum_historical_observations: int = 3,
        maximum_relative_deviation: float = 0.20,
        maximum_absolute_deviation: float = 5.0,
    ):

        self.minimum_history = (
            minimum_historical_observations
        )

        self.relative_tolerance = (
            maximum_relative_deviation
        )

        self.absolute_tolerance = (
            maximum_absolute_deviation
        )

    def expected_seasonality(
        self,
        row,
    ) -> bool:

        if not flag(
            row.get("stat_detected")
        ):

            return False

        if flag(
            row.get("seasonal_detected")
        ):

            return False

        if flag(
            row.get("shift_detected")
        ):

            return False

        history = row.get(
            "seasonal_observations", 0
        )

        if (
            pd.isna(history)
            or history < self.minimum_history
        ):

            return False

        observed = row.get(
            "Units_Observed"
        )

        baseline = row.get(
            "seasonal_baseline"
        )

        if not (
            valid_number(observed)
            and valid_number(baseline)
        ):

            return False

        difference = abs(
            float(observed)
            - float(baseline)
        )

        allowed = max(
            self.absolute_tolerance,

            abs(float(baseline))
            * self.relative_tolerance,
        )

        return difference <= allowed

    @staticmethod
    def classified(
        original: dict,
        code: AnomalyType,
        resolution: str,
        reason: str,
    ) -> dict:

        definition = get_definition(code)

        evidence = original[
            "final_evidence_codes"
        ]

        return {
            **original,

            "final_anomaly_detected": True,

            "final_anomaly": code.value,

            "final_category": (
                definition.category.value
            ),

            "final_resolution": resolution,

            "resolution_reason": reason,

            "final_evidence_codes": list(
                dict.fromkeys(
                    [*evidence, code.value]
                )
            ),
        }

    def evaluate(self, row) -> dict:

        evidence = row.get(
            "evidence_codes", []
        )

        if evidence is None or not isinstance(
            evidence,
            (list, tuple),
        ):

            evidence = []

        original = {
            "final_anomaly_detected": flag(
                row.get("anomaly_detected")
            ),

            "final_anomaly": row.get(
                "primary_anomaly"
            ),

            "final_category": row.get(
                "anomaly_category"
            ),

            "final_resolution": row.get(
                "resolution",
                "not_flagged",
            ),

            "final_evidence_codes": list(
                evidence
            ),

            "resolution_reason": (
                "Original statistical evidence retained"
            ),
        }

        issue = row.get(
            "reconstruction_issue"
        )

        if pd.notna(issue) and str(issue):

            return self.classified(
                original,

                AnomalyType.UNKNOWN_DEMAND,

                Resolution.UNRESOLVED.value,

                str(issue),
            )

        method = row.get(
            "demand_method"
        )

        if (
            method in {
                "stockout_accounting",
                "accounting_only",
            }
            and flag(
                row.get("stockout_detected")
            )
        ):

            return self.classified(
                original,

                AnomalyType.STOCKOUT,

                Resolution.CONFIRMED_STOCKOUT.value,

                "Verified stockout accounting "
                "supports supply-constrained demand",
            )

        if row.get("row_status") == "unknown":

            return original

        if (
            original["final_anomaly_detected"]
            and flag(
                row.get("event_supported")
            )
        ):

            return self.classified(
                original,

                AnomalyType.BUSINESS_EVENT,

                Resolution.REVIEW.value,

                "Overlapping business event "
                "supports the observed demand direction",
            )

        if self.expected_seasonality(row):

            return {
                **original,

                "final_anomaly_detected": False,

                "final_anomaly": None,

                "final_category": None,

                "final_resolution": (
                    Resolution.EXPECTED_PATTERN.value
                ),

                "resolution_reason": (
                    "Demand agrees with established "
                    "same-month seasonal history"
                ),
            }

        return original

    def resolve(
        self,
        dataframe: pd.DataFrame,
    ) -> pd.DataFrame:

        result = dataframe.copy(deep=True)

        rows = [
            self.evaluate(row)
            for _, row in result.iterrows()
        ]

        columns = list(
            self.evaluate({}).keys()
        )

        resolved = pd.DataFrame(
            rows,
            columns=columns,
            index=result.index,
        )

        return pd.concat(
            [result, resolved],
            axis=1,
        )
