
import numpy as np
import pandas as pd

from app.pipeline.features.contracts import (
    prepare_history,
)


SERIES_KEYS = ["SKU_ID", "Region"]

FORECAST_KEYS = [
    "Origin",
    "Target_Date",
    *SERIES_KEYS,
    "Horizon",
]


def month_start(value):

    result = pd.Timestamp(value)

    if pd.isna(result):
        raise ValueError("Missing month")

    return result.to_period(
        "M"
    ).to_timestamp()


def prepare_forecast_keys(
    frame: pd.DataFrame,
    maximum_horizon: int = 19,
) -> pd.DataFrame:

    required = set(FORECAST_KEYS)

    missing = required - set(frame.columns)

    if missing:
        raise KeyError(sorted(missing))

    result = frame.copy()

    for column in ("Origin", "Target_Date"):

        result[column] = pd.to_datetime(
            result[column],
            errors="raise",
        ).dt.to_period("M").dt.to_timestamp()

    for column in SERIES_KEYS:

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
                f"Invalid identifier: {column}"
            )

    if result[FORECAST_KEYS].isna().any().any():
        raise ValueError("Missing forecast keys")

    expected_horizon = (
        (
            result["Target_Date"].dt.year
            - result["Origin"].dt.year
        ) * 12
        + result["Target_Date"].dt.month
        - result["Origin"].dt.month
    )

    supplied_horizon = pd.to_numeric(
        result["Horizon"],
        errors="raise",
    )

    if not expected_horizon.eq(
        supplied_horizon
    ).all():

        raise ValueError(
            "Forecast horizon does not match dates"
        )

    if not expected_horizon.between(
        1, maximum_horizon
    ).all():

        raise ValueError(
            "Forecast horizon outside allowed range"
        )

    result["Horizon"] = expected_horizon.astype(
        "int16"
    )

    if result.duplicated(FORECAST_KEYS).any():

        raise ValueError(
            "Duplicate forecast keys"
        )

    return result.reset_index(drop=True)


class ForecastHistory:

    def __init__(
        self,
        history: pd.DataFrame,
        availability: dict | None = None,
    ):

        self.data = prepare_history(
            history,
            **(availability or {}),
        )

        self.series = {}

        for key, group in self.data.groupby(
            SERIES_KEYS,
            sort=False,
        ):

            self.series[key] = (
                group.set_index("Date")[
                    "history_demand"
                ].sort_index().astype(float)
            )

    def at(
        self,
        sku,
        region,
        origin,
        publication_delay_months=0,
    ) -> pd.Series:

        if (
            not isinstance(
                publication_delay_months, int
            )
            or publication_delay_months < 0
        ):

            raise ValueError(
                "Invalid publication delay"
            )

        cutoff = (
            month_start(origin)
            - pd.DateOffset(
                months=publication_delay_months
            )
        )

        source = self.series.get(
            (sku, region)
        )

        if source is None:

            return pd.Series(
                dtype=float,
                index=pd.DatetimeIndex(
                    [],
                    name="Date",
                ),
            )

        source = source.loc[
            source.index <= cutoff
        ]

        if source.empty:
            return source.copy()

        calendar = pd.date_range(
            source.index.min(),
            cutoff,
            freq="MS",
            name="Date",
        )

        # Missing calendar months remain NaN.
        return source.reindex(calendar)


def validate_predictions(
    frame: pd.DataFrame,
) -> None:

    required = {
        *FORECAST_KEYS,
        "Model",
        "Prediction",
        "Method",
    }

    missing = required - set(frame.columns)

    if missing:
        raise KeyError(sorted(missing))

    if frame.duplicated(
        FORECAST_KEYS + ["Model"]
    ).any():

        raise ValueError(
            "Duplicate model predictions"
        )

    predictions = pd.to_numeric(
        frame["Prediction"],
        errors="raise",
    ).to_numpy(
        dtype=float,
        na_value=np.nan,
    )

    if np.isinf(predictions).any():

        raise ValueError(
            "Infinite forecast values"
        )

    if (predictions < 0).any():

        raise ValueError(
            "Negative forecast values"
        )

    unavailable = np.isnan(predictions)

    if not frame.loc[
        unavailable,
        "Method",
    ].eq("unavailable").all():

        raise ValueError(
            "Missing forecasts require explicit status"
        )

    if frame.loc[
        ~unavailable,
        "Method",
    ].eq("unavailable").any():

        raise ValueError(
            "Available forecasts have invalid status"
        )
