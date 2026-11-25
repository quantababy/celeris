
import math

import numpy as np
import pandas as pd

from app.pipeline.cleaning.units import (
    NumericNormalizer,
)


KEYS = ["Date", "SKU_ID", "Region"]

ACCOUNTING_COLUMNS = [
    "Shipped_Units",
    "Backordered_Units",
    "Lost_Sales",
    "Carried_In_Backlog",
]

REQUIRED_COLUMNS = {
    *KEYS,
    *ACCOUNTING_COLUMNS,
}


class StockoutEngine:

    def __init__(
        self,
        absolute_tolerance: float = 0.01,
        relative_tolerance: float = 0.005,
    ):

        self.atol = absolute_tolerance
        self.rtol = relative_tolerance

        self.parser = NumericNormalizer()

    def close(self, a, b) -> bool:

        return math.isclose(
            float(a),
            float(b),
            abs_tol=self.atol,
            rel_tol=self.rtol,
        )

    def prepare(
        self,
        dataframe: pd.DataFrame,
    ) -> pd.DataFrame:

        missing = (
            REQUIRED_COLUMNS
            - set(dataframe.columns)
        )

        if missing:
            raise KeyError(sorted(missing))

        result = dataframe.copy(deep=True)

        result["Date"] = pd.to_datetime(
            result["Date"],
            format="ISO8601",
            errors="raise",
        ).dt.to_period("M").dt.to_timestamp()

        for column in ("SKU_ID", "Region"):

            result[column] = (
                result[column]
                .astype("string")
                .str.strip()
            )

            if (
                result[column].isna().any()
                or result[column].eq("").any()
            ):

                raise ValueError(
                    f"Invalid stockout key: {column}"
                )

        if result["Date"].isna().any():

            raise ValueError(
                "Invalid stockout dates"
            )

        if result.duplicated(KEYS).any():

            raise ValueError(
                "Duplicate stockout keys; "
                "resolve record grain before accounting"
            )

        return result

    def parse_units(self, raw):

        parsed = self.parser.parse(raw)

        value = parsed.value

        if value is None:
            return None

        if value < 0:
            return None

        if value != value.to_integral_value():
            return None

        if value > 2**53 - 1:
            return None

        return int(value)

    def evaluate(
        self,
        row,
    ) -> dict:

        parsed = {
            column: self.parse_units(
                row.get(column)
            )
            for column in ACCOUNTING_COLUMNS
        }

        result = {
            "stockout_accounting_status": "invalid",

            "stockout_issue": None,

            "stockout_shipped": parsed[
                "Shipped_Units"
            ],

            "stockout_backordered": parsed[
                "Backordered_Units"
            ],

            "stockout_lost_sales": parsed[
                "Lost_Sales"
            ],

            "stockout_carried_in": parsed[
                "Carried_In_Backlog"
            ],

            "requested_demand": None,

            "net_demand_adjustment": None,

            "stockout_detected": None,

            "accounting_confidence": 0.0,
        }

        invalid = [
            column
            for column, value in parsed.items()
            if value is None
        ]

        if invalid:

            result["stockout_issue"] = (
                "Invalid accounting fields: "
                + ", ".join(invalid)
            )

            return result

        shipped = parsed["Shipped_Units"]
        backlog = parsed["Backordered_Units"]
        lost = parsed["Lost_Sales"]
        carry = parsed["Carried_In_Backlog"]

        requested = (
            shipped + backlog + lost - carry
        )

        if requested < 0:

            result["stockout_issue"] = (
                "Negative reconstructed demand"
            )

            return result

        if requested > 2**53 - 1:

            result["stockout_issue"] = (
                "Reconstructed demand exceeds numeric limit"
            )

            return result

        # Optional independently supplied demand.
        reported = row.get("Requested_Units")

        if pd.notna(reported):

            verified = self.parse_units(
                reported
            )

            if (
                verified is None
                or not self.close(
                    requested,
                    verified,
                )
            ):

                result["stockout_issue"] = (
                    "Reported requested units "
                    "do not reconcile"
                )

                return result

        # Validate the optional explicit flag.
        explicit = row.get("Stockout_Flag")

        explicit_flag = None

        if pd.notna(explicit):

            value = str(explicit).strip().casefold()

            if value in {
                "true", "1", "yes"
            }:

                explicit_flag = True

            elif value in {
                "false", "0", "no"
            }:

                explicit_flag = False

            else:

                result["stockout_issue"] = (
                    "Invalid explicit stockout flag"
                )

                return result

        constraint = (
            backlog > 0
            or lost > 0
        )

        if explicit_flag is True:

            constraint = True

        if (
            explicit_flag is False
            and constraint
        ):

            result["stockout_issue"] = (
                "Stockout flag conflicts with "
                "unfulfilled demand evidence"
            )

            return result

        result.update({
            "stockout_accounting_status": "valid",

            "requested_demand": requested,

            "net_demand_adjustment": (
                requested - shipped
            ),

            "stockout_detected": constraint,

            "accounting_confidence": 1.0,
        })

        return result

    def analyze(
        self,
        dataframe: pd.DataFrame,
    ) -> pd.DataFrame:

        prepared = self.prepare(dataframe)

        records = [
            self.evaluate(row)
            for _, row in prepared.iterrows()
        ]

        columns = list(
            self.evaluate({}).keys()
        )

        evidence = pd.DataFrame(
            records,
            columns=columns,
            index=prepared.index,
        )

        result = pd.concat(
            [
                prepared[KEYS],
                evidence,
            ],
            axis=1,
        )

        for column in (
            "stockout_shipped",
            "stockout_backordered",
            "stockout_lost_sales",
            "stockout_carried_in",
            "requested_demand",
            "net_demand_adjustment",
        ):

            result[column] = pd.array(
                result[column],
                dtype="Float64",
            )

        result["stockout_detected"] = pd.array(
            result["stockout_detected"],
            dtype="boolean",
        )

        return result
