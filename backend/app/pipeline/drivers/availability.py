
import re

import numpy as np
import pandas as pd


REQUIRED_COLUMNS = {
    "Date",
    "Indicator",
    "Value",
    "Available_Date",
    "Kind",
}

VINTAGE_KEYS = [
    "Date",
    "Indicator",
    "Available_Date",
    "Kind",
    "Scenario",
]


def month_start(value):

    return (
        pd.Timestamp(value)
        .to_period("M")
        .to_timestamp()
    )


def origin_end(value):

    return (
        pd.Timestamp(value)
        .to_period("M")
        .end_time
    )


def indicator_name(value):

    name = str(value).strip().lower()

    if not re.fullmatch(
        r"[a-z][a-z0-9_]*",
        name,
    ):
        raise ValueError(
            f"Invalid indicator identifier: {value}"
        )

    return name


class MacroVintageStore:

    def __init__(
        self,
        dataframe: pd.DataFrame,
        contracts_confirmed=False,
        allow_projections=False,
    ):

        self.confirmed = contracts_confirmed
        self.allow_projections = allow_projections

        self.data = self.prepare(dataframe)

    @staticmethod
    def prepare(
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
            errors="raise",
            utc=True,
        ).dt.tz_convert(None).dt.to_period(
            "M"
        ).dt.to_timestamp()

        result["Available_Date"] = (
            pd.to_datetime(
                result["Available_Date"],
                errors="raise",
                utc=True,
            ).dt.tz_convert(None)
        )

        if result[
            ["Date", "Available_Date"]
        ].isna().any().any():

            raise ValueError(
                "Missing macroeconomic dates"
            )

        if result["Indicator"].isna().any():

            raise ValueError(
                "Missing indicator identifier"
            )

        result["Indicator"] = (
            result["Indicator"]
            .map(indicator_name)
        )

        result["Value"] = pd.to_numeric(
            result["Value"],
            errors="raise",
        ).astype(float)

        if not np.isfinite(
            result["Value"]
        ).all():

            raise ValueError(
                "Nonfinite macroeconomic values"
            )

        result["Kind"] = (
            result["Kind"]
            .astype("string")
            .str.lower()
            .str.strip()
        )

        if not result["Kind"].isin(
            ["actual", "projection"]
        ).all():

            raise ValueError(
                "Invalid macroeconomic observation kind"
            )

        if "Scenario" not in result:

            result["Scenario"] = "baseline"

        result["Scenario"] = (
            result["Scenario"]
            .astype("string")
            .str.strip()
        )

        if (
            result["Scenario"].isna().any()
            or result["Scenario"].eq("").any()
        ):

            raise ValueError(
                "Invalid scenario identifier"
            )

        result.loc[
            result["Kind"].eq("actual"),
            "Scenario",
        ] = "baseline"

        actual = result["Kind"].eq("actual")

        premature = (
            actual
            & result["Available_Date"].lt(
                result["Date"]
            )
        )

        if premature.any():

            raise ValueError(
                "Actual observation released "
                "before its reference month"
            )

        result = result.drop_duplicates(
            subset=[
                *VINTAGE_KEYS,
                "Value",
            ]
        )

        if result.duplicated(
            VINTAGE_KEYS
        ).any():

            raise ValueError(
                "Conflicting macroeconomic vintages"
            )

        return result.sort_values(
            [
                "Indicator",
                "Date",
                "Available_Date",
            ]
        ).reset_index(drop=True)

    def snapshot(
        self,
        origin,
        scenario="baseline",
        include_projections=False,
    ) -> pd.DataFrame:

        if not self.confirmed:

            return self.data.iloc[:0].copy()

        cutoff = origin_end(origin)
        reference = month_start(origin)

        known = self.data.loc[
            self.data["Available_Date"].le(
                cutoff
            )
        ].copy()

        actual = known.loc[
            known["Kind"].eq("actual")
            & known["Date"].le(reference)
        ].copy()

        actual = actual.drop_duplicates(
            ["Date", "Indicator"],
            keep="last",
        )

        if not (
            include_projections
            and self.allow_projections
        ):

            return actual.reset_index(drop=True)

        projected = known.loc[
            known["Kind"].eq("projection")
            & known["Scenario"].eq(scenario)
        ].copy()

        projected = projected.drop_duplicates(
            ["Date", "Indicator"],
            keep="last",
        )

        combined = pd.concat(
            [projected, actual],
            ignore_index=True,
        )

        # Known actuals take precedence over
        # projections for the same reference month.
        combined = combined.drop_duplicates(
            ["Date", "Indicator"],
            keep="last",
        )

        return combined.sort_values(
            ["Indicator", "Date"]
        ).reset_index(drop=True)
