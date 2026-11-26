
import numpy as np
import pandas as pd

from app.pipeline.drivers.availability import (
    month_start,
)

from app.pipeline.drivers.macro import (
    transform_series,
)

from app.pipeline.drivers.significance import (
    circular_shift_test,
    adjust_pvalues,
)


REPORT_COLUMNS = [
    "Origin",
    "Indicator",
    "Lag",
    "Demand_Transform",
    "Indicator_Transform",
    "Correlation",
    "Absolute_Correlation",
    "Pairs",
    "P_Value",
    "Adjusted_P_Value",
    "Valid_Shifts",
]


class LeadLagAnalyzer:

    def __init__(
        self,
        minimum_lag=0,
        maximum_lag=12,
        minimum_pairs=36,
        demand_transform="diff_1",
        indicator_transform="diff_1",
        correction_method="by",
    ):

        if not (
            0 <= minimum_lag <= maximum_lag
        ):

            raise ValueError(
                "Invalid lead-lag range"
            )

        if minimum_pairs < 3:

            raise ValueError(
                "Insufficient minimum pairs"
            )

        self.minimum_lag = minimum_lag
        self.maximum_lag = maximum_lag
        self.minimum_pairs = minimum_pairs

        self.demand_transform = demand_transform
        self.indicator_transform = indicator_transform

        self.correction_method = (
            correction_method
        )

    @staticmethod
    def prepare_demand(
        demand: pd.Series,
        cutoff,
    ) -> pd.Series:

        result = demand.copy()

        result.index = pd.to_datetime(
            result.index,
            errors="raise",
        ).to_period("M").to_timestamp()

        if result.index.has_duplicates:

            raise ValueError(
                "Duplicate monthly demand observations"
            )

        result = result.sort_index()

        result = result.loc[
            result.index <= cutoff
        ]

        return result

    def analyze(
        self,
        demand: pd.Series,
        macro_snapshot: pd.DataFrame,
        origin,
        demand_delay_months=0,
    ) -> pd.DataFrame:

        if demand_delay_months < 0:

            raise ValueError(
                "Negative demand publication delay"
            )

        origin = month_start(origin)

        cutoff = origin - pd.DateOffset(
            months=demand_delay_months
        )

        demand = self.prepare_demand(
            demand,
            cutoff,
        )

        if demand.empty:

            return pd.DataFrame(
                columns=REPORT_COLUMNS
            )

        # Driver discovery never uses projections.
        actual = macro_snapshot.loc[
            macro_snapshot["Kind"].eq("actual")
            & macro_snapshot["Date"].le(origin)
        ].copy()

        if actual.empty:

            return pd.DataFrame(
                columns=REPORT_COLUMNS
            )

        if actual.duplicated(
            ["Date", "Indicator"]
        ).any():

            raise ValueError(
                "Driver analysis requires one vintage "
                "per indicator and reference month"
            )

        first = min(
            demand.index.min(),
            actual["Date"].min(),
        )

        calendar = pd.date_range(
            first,
            cutoff,
            freq="MS",
        )

        y = transform_series(
            demand.reindex(calendar),
            self.demand_transform,
        )

        records = []

        for indicator, group in actual.groupby(
            "Indicator",
            sort=True,
        ):

            raw = group.set_index(
                "Date"
            )["Value"].reindex(calendar)

            transformed = transform_series(
                raw,
                self.indicator_transform,
            )

            for lag in range(
                self.minimum_lag,
                self.maximum_lag + 1,
            ):

                x = transformed.shift(lag)

                evidence = circular_shift_test(
                    x.to_numpy(),
                    y.to_numpy(),
                    minimum_pairs=self.minimum_pairs,
                )

                correlation = evidence[
                    "correlation"
                ]

                records.append({
                    "Origin": origin,

                    "Indicator": indicator,

                    "Lag": lag,

                    "Demand_Transform":
                        self.demand_transform,

                    "Indicator_Transform":
                        self.indicator_transform,

                    "Correlation": correlation,

                    "Absolute_Correlation": abs(
                        correlation
                    ),

                    "Pairs": evidence["pairs"],

                    "P_Value": evidence["p_value"],

                    "Valid_Shifts":
                        evidence["valid_shifts"],
                })

        report = pd.DataFrame(records)

        report["Adjusted_P_Value"] = (
            adjust_pvalues(
                report["P_Value"].to_numpy(),
                method=self.correction_method,
            )
        )

        return report[REPORT_COLUMNS].sort_values(
            [
                "Absolute_Correlation",
                "Pairs",
                "Indicator",
                "Lag",
            ],

            ascending=[
                False,
                False,
                True,
                True,
            ],

            na_position="last",

        ).reset_index(drop=True)
