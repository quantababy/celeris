
import numpy as np
import pandas as pd

from app.pipeline.anomalies.statistical import (
    prepare_grid,
    SERIES_KEYS,
)


class OrderingCycleDetector:

    def __init__(
        self,
        supported_cycles=(2, 3, 6),
        minimum_orders: int = 6,
        minimum_support: float = 0.90,
        lookback_months: int = 36,
    ):

        if not supported_cycles or any(
            cycle < 2
            for cycle in supported_cycles
        ):
            raise ValueError(
                "Cycles must be at least two months"
            )

        if minimum_orders < 3:
            raise ValueError(
                "Insufficient minimum orders"
            )

        if not 0 < minimum_support <= 1:
            raise ValueError(
                "Minimum support must be between 0 and 1"
            )

        if lookback_months < 1:
            raise ValueError(
                "Lookback must be positive"
            )

        self.cycles = tuple(supported_cycles)
        self.minimum_orders = minimum_orders
        self.minimum_support = minimum_support
        self.lookback = lookback_months

    @staticmethod
    def month_number(date):

        return date.year * 12 + date.month

    def detect(
        self,
        frame: pd.DataFrame,
    ) -> pd.DataFrame:

        result = prepare_grid(frame)

        # Prevent collision with retrospective
        # cycle support generated during WS1.
        result = result.drop(
            columns=["cycle_support"],
            errors="ignore",
        )

        evidence = []

        for _, group in result.groupby(
            SERIES_KEYS,
            sort=False,
        ):

            positive_months = []

            for _, row in group.iterrows():

                month = self.month_number(
                    row["Date"]
                )

                history = [
                    previous
                    for previous in positive_months
                    if previous >= month - self.lookback
                ]

                item = {
                    "cycle_estimate": None,
                    "cycle_causal_support": None,
                    "cycle_expected_order": None,
                    "cycle_detected": False,
                    "cycle_reason": None,
                }

                if len(history) >= self.minimum_orders:

                    gaps = np.diff(history)

                    estimates = [
                        (
                            cycle,
                            float(
                                np.mean(gaps == cycle)
                            ),
                        )
                        for cycle in self.cycles
                    ]

                    cycle, support = max(
                        estimates,
                        key=lambda pair: pair[1],
                    )

                    phases = {
                        value % cycle
                        for value in history
                    }

                    if (
                        support >= self.minimum_support
                        and len(phases) == 1
                    ):

                        scheduled = (
                            month % cycle
                            == history[-1] % cycle
                        )

                        item.update({
                            "cycle_estimate": cycle,
                            "cycle_causal_support": support,
                            "cycle_expected_order": scheduled,
                        })

                        if row["_eligible"]:

                            units = float(
                                row["Units_Observed"]
                            )

                            if scheduled and units == 0:

                                item["cycle_detected"] = True

                                item["cycle_reason"] = (
                                    "Zero during expected order month"
                                )

                            elif not scheduled and units > 0:

                                item["cycle_detected"] = True

                                item["cycle_reason"] = (
                                    "Positive demand outside expected cycle"
                                )

                evidence.append(item)

                # Add the current observation only
                # after evaluating its anomaly status.
                if (
                    row["_eligible"]
                    and row["Units_Observed"] > 0
                ):

                    positive_months.append(month)

        columns = [
            "cycle_estimate",
            "cycle_causal_support",
            "cycle_expected_order",
            "cycle_detected",
            "cycle_reason",
        ]

        return pd.concat(
            [
                result.drop(columns="_eligible"),

                pd.DataFrame(
                    evidence,
                    columns=columns,
                    index=result.index,
                ),
            ],
            axis=1,
        )


def apply_cycle_evidence(
    frame: pd.DataFrame,
) -> pd.DataFrame:

    result = frame.copy(deep=True)

    for idx, row in result.iterrows():

        detected = row.get(
            "cycle_detected", False
        )

        if pd.isna(detected) or not bool(detected):
            continue

        codes = list(
            row["final_evidence_codes"]
        )

        result.at[
            idx, "final_evidence_codes"
        ] = list(
            dict.fromkeys([*codes, "A05"])
        )

        current = row.get("final_anomaly")

        # Do not override verified stockouts,
        # business events, unresolved demand,
        # or structural change classifications.
        if current in {
            "A12", "A13", "A14", "A06", "A07"
        }:
            continue

        result.at[
            idx, "final_anomaly_detected"
        ] = True

        result.at[
            idx, "final_anomaly"
        ] = "A05"

        result.at[
            idx, "final_category"
        ] = "seasonal"

        result.at[
            idx, "final_resolution"
        ] = "review"

        result.at[
            idx, "resolution_reason"
        ] = row["cycle_reason"]

    return result
