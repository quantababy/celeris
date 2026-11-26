
import numpy as np
import pandas as pd

from app.pipeline.forecasting.metrics import (
    pinball_loss,
    interval_metrics,
    point_metrics,
)


def evaluate_probabilistic(
    frame,
    nominal_coverage=0.80,
):

    actual = frame[
        "Actual"
    ].to_numpy(
        dtype=float,
        na_value=np.nan,
    )

    lower = frame["P10"].to_numpy(
        dtype=float,
        na_value=np.nan,
    )

    median = frame["P50"].to_numpy(
        dtype=float,
        na_value=np.nan,
    )

    upper = frame["P90"].to_numpy(
        dtype=float,
        na_value=np.nan,
    )

    result = interval_metrics(
        actual,
        lower,
        upper,

        nominal_coverage=nominal_coverage,
    )

    result.update({

        "pinball_p10": pinball_loss(
            actual, lower, 0.1
        ),

        "pinball_p50": pinball_loss(
            actual, median, 0.5
        ),

        "pinball_p90": pinball_loss(
            actual, upper, 0.9
        ),
    })

    valid = (
        np.isfinite(actual)
        & np.isfinite(lower)
        & np.isfinite(median)
        & np.isfinite(upper)
        & (actual >= 0)
    )

    for name, values, level in [
        ("p10", lower, 0.1),
        ("p50", median, 0.5),
        ("p90", upper, 0.9),
    ]:

        if valid.any():

            below = float(
                np.mean(
                    actual[valid] < values[valid]
                )
            )

            at_or_below = float(
                np.mean(
                    actual[valid] <= values[valid]
                )
            )

            result[
                f"{name}_below_rate"
            ] = below

            result[
                f"{name}_at_or_below_rate"
            ] = at_or_below

            result[
                f"{name}_calibration_gap"
            ] = max(
                below - level,

                level - at_or_below,

                0,
            )

        else:

            result[
                f"{name}_below_rate"
            ] = None

            result[
                f"{name}_at_or_below_rate"
            ] = None

            result[
                f"{name}_calibration_gap"
            ] = None

    result["median_mae"] = point_metrics(
        actual,
        median,
    )["mae"]

    losses = [
        result["pinball_p10"],
        result["pinball_p50"],
        result["pinball_p90"],
    ]

    result["mean_pinball_loss"] = (
        float(np.mean(losses))

        if all(
            value is not None
            for value in losses
        )

        else None
    )

    if "Quantile_Crossing" in frame:

        complete = frame[
            ["P10", "P50", "P90"]
        ].notna().all(axis=1)

        result["raw_crossing_rate"] = (
            float(
                frame.loc[
                    complete,
                    "Quantile_Crossing",
                ].mean()
            )

            if complete.any()

            else None
        )

    if "Zero_Probability" in frame:

        probabilities = frame[
            "Zero_Probability"
        ].to_numpy(
            dtype=float,
            na_value=np.nan,
        )

        available = (
            np.isfinite(actual)
            & (actual >= 0)
            & np.isfinite(probabilities)
            & (probabilities >= 0)
            & (probabilities <= 1)
        )

        result["zero_probability_brier"] = (
            float(
                np.mean(
                    (
                        probabilities[available]

                        - (
                            actual[available] == 0
                        ).astype(float)
                    ) ** 2
                )
            )

            if available.any()

            else None
        )

    return result


def probabilistic_report(
    scored,
    group_columns=(),
):

    if not group_columns:

        return pd.DataFrame([
            evaluate_probabilistic(
                scored
            )
        ])

    records = []

    for key, group in scored.groupby(
        list(group_columns),
        dropna=False,
        sort=True,
    ):

        if not isinstance(key, tuple):

            key = (key,)

        records.append({

            **dict(
                zip(group_columns, key)
            ),

            **evaluate_probabilistic(
                group
            ),
        })

    return pd.DataFrame(records)
