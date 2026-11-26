
import numpy as np
import pandas as pd

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    prepare_forecast_keys,
)

from app.pipeline.forecasting.validation import (
    validate_probabilistic,
)


BOTTOM_KEYS = [
    "SKU_ID",
    "Region",
]

VALUE_COLUMNS = [
    "Point_Forecast",
    "P10",
    "P50",
    "P90",
]


def prepare_bottom_forecasts(
    forecasts,
    require_complete=True,
):

    if forecasts.empty:
        raise ValueError(
            "Empty bottom forecast dataset"
        )

    frame = prepare_forecast_keys(
        forecasts
    ).reset_index(drop=True)

    validate_probabilistic(frame)

    if "Product_Family" not in frame:

        raise KeyError(
            "Product_Family"
        )

    frame["Product_Family"] = (
        frame["Product_Family"]
        .astype("string")
        .str.strip()
    )

    if (
        frame["Product_Family"].isna().any()
        or frame["Product_Family"].eq("").any()
    ):

        raise ValueError(
            "Missing product family"
        )

    family_counts = frame.groupby(
        "SKU_ID"
    )["Product_Family"].nunique()

    if family_counts.gt(1).any():

        raise ValueError(
            "Conflicting SKU family assignments"
        )

    values = frame[
        VALUE_COLUMNS
    ].to_numpy(
        dtype=float,
        na_value=np.nan,
    )

    if np.isinf(values).any():

        raise ValueError(
            "Infinite bottom forecasts"
        )

    if require_complete and (
        not np.isfinite(values).all()
    ):

        raise ValueError(
            "Incomplete bottom forecasts"
        )

    return frame
