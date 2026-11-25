
import numpy as np
import pandas as pd


KEYS = ["Date", "SKU_ID", "Region"]
SERIES_KEYS = ["SKU_ID", "Region"]

REQUIRED_COLUMNS = {
    *KEYS,
    "Demand_Unconstrained",
    "demand_method",
    "row_status",
}


def prepare_history(
    dataframe: pd.DataFrame,
    allow_observed_proxy: bool = True,
    allow_accounting_adjusted: bool = True,
    allow_inferred_zero: bool = False,
    allow_accounting_only: bool = False,
) -> pd.DataFrame:

    missing = REQUIRED_COLUMNS - set(
        dataframe.columns
    )

    if missing:
        raise KeyError(sorted(missing))

    result = dataframe.copy(deep=True)

    result["Date"] = pd.to_datetime(
        result["Date"],
        errors="raise",
    ).dt.to_period("M").dt.to_timestamp()

    for column in SERIES_KEYS:

        result[column] = (
            result[column]
            .astype("string")
            .str.strip()
        )

        invalid = (
            result[column].isna()
            | result[column].str.casefold().isin({
                "", "none", "null", "nan", "n/a"
            })
        )

        if invalid.any():

            raise ValueError(
                f"Invalid series identifier: {column}"
            )

    if result["Date"].isna().any():

        raise ValueError(
            "Missing historical dates"
        )

    if result.duplicated(KEYS).any():

        raise ValueError(
            "Duplicate historical monthly keys"
        )

    allowed = set()

    if allow_observed_proxy:
        allowed.add("observed_proxy")

    if allow_accounting_adjusted:
        allowed.add("stockout_accounting")

    if allow_inferred_zero:
        allowed.add("inferred_zero")

    if allow_accounting_only:
        allowed.add("accounting_only")

    values = pd.to_numeric(
        result["Demand_Unconstrained"],
        errors="coerce",
    ).astype("Float64")

    numeric = values.to_numpy(
        dtype=float,
        na_value=np.nan,
    )

    eligible = (
        result["demand_method"].isin(allowed)
        & result["row_status"].ne("structural")
        & np.isfinite(numeric)
        & (numeric >= 0)
    )

    result["history_demand"] = values.where(
        eligible
    )

    result["history_eligible"] = (
        eligible.fillna(False)
    )

    return result.sort_values(
        [*SERIES_KEYS, "Date"]
    ).reset_index(drop=True)


def dense_history(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:

    if dataframe.empty:

        return dataframe.copy()

    frames = []

    for (sku, region), group in dataframe.groupby(
        SERIES_KEYS,
        sort=False,
    ):

        indexed = group.set_index("Date")

        calendar = pd.date_range(
            indexed.index.min(),
            indexed.index.max(),
            freq="MS",
            name="Date",
        )

        dense = indexed.reindex(
            calendar
        )

        dense["SKU_ID"] = sku
        dense["Region"] = region

        dense["row_status"] = (
            dense["row_status"].fillna("unknown")
        )

        dense["demand_method"] = (
            dense["demand_method"].fillna("unknown")
        )

        dense["history_eligible"] = (
            dense["history_eligible"]
            .fillna(False)
            .astype(bool)
        )

        frames.append(
            dense.reset_index()
        )

    return pd.concat(
        frames,
        ignore_index=True,
    )
