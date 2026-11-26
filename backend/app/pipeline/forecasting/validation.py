
import numpy as np
import pandas as pd

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    prepare_forecast_keys,
)


QUANTILE_COLUMNS = [
    "P10",
    "P50",
    "P90",
]


def repair_quantiles(values):

    matrix = np.asarray(
        values,
        dtype=float,
    ).copy()

    if (
        matrix.ndim != 2
        or matrix.shape[1] != 3
    ):

        raise ValueError(
            "Expected three quantile columns"
        )

    if np.isinf(matrix).any():

        raise ValueError(
            "Infinite quantile predictions"
        )

    complete = np.isfinite(
        matrix
    ).all(axis=1)

    crossing = np.zeros(
        len(matrix),
        dtype=bool,
    )

    crossing[complete] = (
        np.diff(
            matrix[complete],
            axis=1,
        ) < 0
    ).any(axis=1)

    matrix[complete] = np.sort(
        np.maximum(
            matrix[complete],
            0,
        ),
        axis=1,
    )

    # Do not fabricate missing quantiles.
    matrix[~complete] = np.nan

    return matrix, crossing


def validate_probabilistic(
    frame: pd.DataFrame,
):

    required = {
        *FORECAST_KEYS,

        *QUANTILE_COLUMNS,

        "Quantile_Method",

        "Point_Forecast",
    }

    missing = required - set(
        frame.columns
    )

    if missing:

        raise KeyError(sorted(missing))

    prepare_forecast_keys(
        frame,
        maximum_horizon=19,
    )

    matrix = frame[
        QUANTILE_COLUMNS
    ].to_numpy(
        dtype=float,
        na_value=np.nan,
    )

    if np.isinf(matrix).any():

        raise ValueError(
            "Infinite quantile values"
        )

    complete = np.isfinite(
        matrix
    ).all(axis=1)

    missing = np.isnan(
        matrix
    ).all(axis=1)

    if not (complete | missing).all():

        raise ValueError(
            "Partially missing quantile predictions"
        )

    if (matrix[complete] < 0).any():

        raise ValueError(
            "Negative quantile forecasts"
        )

    if (
        np.diff(
            matrix[complete],
            axis=1,
        ) < 0
    ).any():

        raise ValueError(
            "Crossing quantile forecasts"
        )

    unavailable = frame[
        "Quantile_Method"
    ].eq("unavailable")

    if not np.array_equal(
        unavailable.to_numpy(dtype=bool),
        missing,
    ):

        raise ValueError(
            "Quantile availability mismatch"
        )

    point = pd.to_numeric(
        frame["Point_Forecast"],
        errors="raise",
    ).to_numpy(
        dtype=float,
        na_value=np.nan,
    )

    if (
        np.isinf(point).any()
        or (point < 0).any()
    ):

        raise ValueError(
            "Invalid point forecasts"
        )

    if "Zero_Probability" in frame:

        probability = frame[
            "Zero_Probability"
        ].to_numpy(
            dtype=float,
            na_value=np.nan,
        )

        if (
            np.isinf(probability).any()
            or (probability < 0).any()
            or (probability > 1).any()
        ):

            raise ValueError(
                "Invalid zero-demand probability"
            )
