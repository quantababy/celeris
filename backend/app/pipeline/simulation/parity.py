
import numpy as np
import pandas as pd

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
)


def compare_predictions(
    reference,
    candidate,
    absolute_tolerance=1e-6,
    relative_tolerance=1e-7,
):

    keys = [
        *FORECAST_KEYS,
        "Model",
    ]

    for tolerance in [
        absolute_tolerance,
        relative_tolerance,
    ]:

        if (
            not np.isfinite(tolerance)

            or tolerance < 0
        ):

            raise ValueError(
                "Invalid parity tolerance"
            )

    for frame in [
        reference,
        candidate,
    ]:

        if frame.empty:

            raise ValueError(
                "Empty parity dataset"
            )

        if frame.duplicated(keys).any():

            raise ValueError(
                "Duplicate parity keys"
            )

    merged = reference[
        keys + ["Prediction"]
    ].merge(

        candidate[
            keys + ["Prediction"]
        ],

        on=keys,

        how="outer",

        suffixes=(
            "_reference",
            "_candidate",
        ),

        indicator=True,

        validate="one_to_one",
    )

    if not merged["_merge"].eq(
        "both"
    ).all():

        raise ValueError(
            "Prediction parity key mismatch"
        )

    expected = merged[
        "Prediction_reference"
    ].to_numpy(
        dtype=float,
        na_value=np.nan,
    )

    actual = merged[
        "Prediction_candidate"
    ].to_numpy(
        dtype=float,
        na_value=np.nan,
    )

    if (
        np.isinf(expected).any()

        or np.isinf(actual).any()

        or (expected < 0).any()

        or (actual < 0).any()
    ):

        raise ValueError(
            "Invalid parity predictions"
        )

    availability_match = np.array_equal(

        np.isnan(expected),

        np.isnan(actual),
    )

    valid = (
        np.isfinite(expected)

        & np.isfinite(actual)
    )

    difference = np.abs(
        expected[valid]
        - actual[valid]
    )

    matched = np.isclose(

        expected[valid],

        actual[valid],

        atol=absolute_tolerance,

        rtol=relative_tolerance,
    )

    passed = bool(

        availability_match

        and valid.any()

        and matched.all()
    )

    report = {
        "passed": passed,

        "rows": len(merged),

        "compared_rows": int(
            valid.sum()
        ),

        "availability_match":
            availability_match,

        "mismatched_rows": int(
            (~matched).sum()
        ),

        "maximum_absolute_error": (
            float(difference.max())

            if valid.any()

            else None
        ),

        "mean_absolute_error": (
            float(difference.mean())

            if valid.any()

            else None
        ),
    }

    return report


def require_parity(
    reference,
    candidate,
    **tolerances,
):

    report = compare_predictions(
        reference,
        candidate,
        **tolerances,
    )

    if not report["passed"]:

        raise ValueError(
            f"Frozen model parity failed: {report}"
        )

    return report
