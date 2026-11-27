
import numpy as np
import pandas as pd


KEYS = ["Date", "SKU_ID", "Region"]

SERIES_KEYS = ["SKU_ID", "Region"]

HISTORY_COLUMNS = {
    *KEYS,
    "Units_Observed",
    "Demand_Unconstrained",
    "Demand_Adjustment",
    "demand_method",
    "row_status",
}


def require_columns(frame, columns):

    missing = set(columns) - set(frame.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )


def month_start(value):

    value = pd.Timestamp(value)

    if pd.isna(value):
        raise ValueError("Missing month")

    if value.tzinfo is not None:
        raise ValueError("Timezone-aware month unsupported")

    return value.to_period("M").to_timestamp()


def prepare_identifiers(frame, columns):

    for column in columns:

        frame[column] = (
            frame[column]
            .astype("string")
            .str.strip()
        )

        if (
            frame[column].isna().any()
            or frame[column].eq("").any()
        ):
            raise ValueError(
                f"Invalid identifier: {column}"
            )

    return frame


def numeric_column(frame, column, signed=False):

    values = pd.to_numeric(
        frame[column],
        errors="raise",
    ).astype("Float64")

    array = values.to_numpy(
        dtype=float,
        na_value=np.nan,
    )

    if np.isinf(array).any():
        raise ValueError(
            f"Infinite values in {column}"
        )

    if not signed and (array < 0).any():
        raise ValueError(
            f"Negative values in {column}"
        )

    return values


def prepare_history(frame):

    require_columns(frame, HISTORY_COLUMNS)

    result = frame.copy(deep=True)

    result["Date"] = pd.to_datetime(
        result["Date"],
        errors="raise",
        format="ISO8601",
    )

    canonical = (
        result["Date"]
        .dt.to_period("M")
        .dt.to_timestamp()
    )

    if (
        result["Date"].isna().any()
        or not result["Date"].eq(canonical).all()
    ):
        raise ValueError(
            "History dates must be valid month-start dates"
        )

    result = prepare_identifiers(
        result,
        SERIES_KEYS,
    )

    if result.duplicated(KEYS).any():
        raise ValueError(
            "Duplicate historical demand keys"
        )

    for column in [
        "Units_Observed",
        "Demand_Unconstrained",
    ]:
        result[column] = numeric_column(
            result,
            column,
        )

    result["Demand_Adjustment"] = numeric_column(
        result,
        "Demand_Adjustment",
        signed=True,
    )

    for column in ["demand_method", "row_status"]:

        result[column] = result[column].astype(
            "string"
        )

        if result[column].isna().any():
            raise ValueError(
                f"Missing {column}"
            )

    return result.sort_values(
        SERIES_KEYS + ["Date"]
    ).reset_index(drop=True)


def nullable_sum(values):

    value = values.sum(min_count=1)

    return None if pd.isna(value) else float(value)


def complete_sum(values):

    if len(values) == 0 or values.isna().any():
        return None

    return float(values.sum())


def percent_change(previous, current):

    if (
        previous is None
        or current is None
        or previous <= 0
    ):
        return None

    return (current - previous) / previous * 100.0


def paired_demand(
    left,
    right,
    minimum_months,
):

    paired = pd.concat(
        [
            left.rename("left"),
            right.rename("right"),
        ],
        axis=1,
    ).dropna()

    count = len(paired)

    if count < minimum_months:

        return {
            "comparable_months": count,
            "left_units": None,
            "right_units": None,
            "complete": False,
        }

    return {
        "comparable_months": count,
        "left_units": float(paired["left"].sum()),
        "right_units": float(paired["right"].sum()),
        "complete": True,
    }
