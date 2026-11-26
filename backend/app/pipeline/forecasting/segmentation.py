
import numpy as np
import pandas as pd

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    prepare_forecast_keys,
)


SEGMENT_COLUMNS = [
    "Demand_Class",
    "Product_Family",
    "Horizon_Band",
]


def horizon_bands(
    horizons,
    boundaries=(3, 6, 12, 19),
):

    boundaries = tuple(boundaries)

    if (
        not boundaries

        or any(
            not isinstance(value, int)
            or value < 1
            for value in boundaries
        )

        or tuple(sorted(set(boundaries)))
        != boundaries
    ):

        raise ValueError(
            "Invalid horizon boundaries"
        )

    labels = []

    start = 1

    for end in boundaries:

        labels.append(
            f"{start:02d}-{end:02d}"
        )

        start = end + 1

    result = pd.cut(
        horizons,
        bins=[0, *boundaries],
        labels=labels,
        include_lowest=False,
    )

    if result.isna().any():

        raise ValueError(
            "Unclassified forecast horizon"
        )

    return result.astype("string")


def attach_segments(
    predictions,
    features,
    boundaries=(3, 6, 12, 19),
):

    frame = prepare_forecast_keys(
        features,
        maximum_horizon=max(boundaries),
    )

    metadata = frame[
        FORECAST_KEYS
    ].copy()

    for source, target in [
        ("demand_class", "Demand_Class"),
        ("Product_Family", "Product_Family"),
    ]:

        if source in frame:

            metadata[target] = (
                frame[source]
                .astype("string")
                .fillna("unknown")
            )

        else:

            metadata[target] = "unknown"

    metadata["Horizon_Band"] = (
        horizon_bands(
            metadata["Horizon"],
            boundaries,
        )
    )

    result = predictions.merge(
        metadata,
        on=FORECAST_KEYS,
        how="left",
        validate="many_to_one",
        indicator="_segment_match",
    )

    if not result[
        "_segment_match"
    ].eq("both").all():

        raise ValueError(
            "Predictions without feature metadata"
        )

    return result.drop(
        columns="_segment_match"
    )
