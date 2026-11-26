
import numpy as np
import pandas as pd


def origin_batches(
    snapshots: pd.DataFrame,
    horizon: int = 19,
    batch_origins: int = 3,
    maximum_batch_rows: int = 250000,
):

    if min(
        horizon,
        batch_origins,
        maximum_batch_rows,
    ) < 1:
        raise ValueError("Invalid batch configuration")

    origins = sorted(
        snapshots["Origin"].unique()
    )

    for start in range(
        0,
        len(origins),
        batch_origins,
    ):

        selected = origins[
            start:start + batch_origins
        ]

        batch = snapshots.loc[
            snapshots["Origin"].isin(selected)
        ]

        capacity = maximum_batch_rows // horizon

        if capacity < 1:
            raise ValueError(
                "Batch limit smaller than horizon"
            )

        for position in range(
            0,
            len(batch),
            capacity,
        ):

            yield batch.iloc[
                position:position + capacity
            ].copy()


def compact_features(
    frame: pd.DataFrame,
    feature_columns: list[str],
) -> pd.DataFrame:

    result = frame.copy()

    for column in feature_columns:

        series = result[column]

        if pd.api.types.is_float_dtype(
            series.dtype
        ):

            values = series.to_numpy(
                dtype=float,
                na_value=np.nan,
            )

            finite = values[
                np.isfinite(values)
            ]

            if len(finite) and (
                np.abs(finite).max()
                > np.finfo(np.float32).max
            ):
                continue

            result[column] = (
                series.astype("float32")
            )

    return result
