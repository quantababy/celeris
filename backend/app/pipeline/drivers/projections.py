
import numpy as np
import pandas as pd

from app.pipeline.drivers.availability import (
    month_start,
    indicator_name,
)

from app.pipeline.drivers.macro import (
    METHODS,
)


def lookup_value(
    table: pd.DataFrame,
    date,
    indicator,
    method,
):

    date = month_start(date)

    column = f"{indicator}__{method}"

    if (
        date not in table.index
        or column not in table.columns
    ):

        return np.nan

    value = table.at[
        date,
        column,
    ]

    if pd.isna(value):

        return np.nan

    return float(value)


def projection_dependency(
    snapshot: pd.DataFrame,
    indicator,
    date,
    method,
):

    date = month_start(date)

    required_dates = [date]

    if method in {
        "diff_1", "pct_1"
    }:

        required_dates.append(
            date - pd.DateOffset(months=1)
        )

    elif method in {
        "diff_12", "pct_12"
    }:

        required_dates.append(
            date - pd.DateOffset(months=12)
        )

    rows = snapshot.loc[
        snapshot["Indicator"].eq(indicator)
        & snapshot["Date"].isin(
            required_dates
        )
    ]

    if len(rows) != len(required_dates):

        return None

    return bool(
        rows["Kind"].eq("projection").any()
    )


class TargetMacroAligner:

    def __init__(
        self,
        indicators,
        method="diff_1",
    ):

        if method not in METHODS:

            raise ValueError(
                "Unsupported target transformation"
            )

        self.indicators = tuple(
            dict.fromkeys(
                indicator_name(value)
                for value in indicators
            )
        )

        self.method = method

    def features(
        self,
        target,
        selected: pd.DataFrame,
        transformed: pd.DataFrame,
        snapshot: pd.DataFrame,
    ) -> dict:

        target = month_start(target)

        selected_lags = {
            row["Indicator"]: int(row["Lag"])

            for _, row in selected.iterrows()
        }

        result = {}

        for indicator in self.indicators:

            prefix = (
                f"macro_{indicator}_target"
            )

            lag = selected_lags.get(
                indicator
            )

            result[
                f"{prefix}_selected"
            ] = int(lag is not None)

            result[
                f"{prefix}_lead"
            ] = (
                lag if lag is not None
                else np.nan
            )

            result[
                f"{prefix}_value"
            ] = np.nan

            result[
                f"{prefix}_available"
            ] = 0

            result[
                f"{prefix}_uses_projection"
            ] = np.nan

            if lag is None:
                continue

            reference = target - pd.DateOffset(
                months=lag
            )

            value = lookup_value(
                transformed,
                reference,
                indicator,
                self.method,
            )

            if not np.isfinite(value):
                continue

            projected = projection_dependency(
                snapshot,
                indicator,
                reference,
                self.method,
            )

            if projected is None:
                continue

            result[
                f"{prefix}_value"
            ] = value

            result[
                f"{prefix}_available"
            ] = 1

            result[
                f"{prefix}_uses_projection"
            ] = int(projected)

        return result
