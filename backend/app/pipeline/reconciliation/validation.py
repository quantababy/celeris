
import numpy as np

from app.pipeline.reconciliation.bottom_up import (
    BottomUpReconciler,
)


def validate_coherence(
    hierarchy,
    bottom,
    aggregate,
    tolerance=1e-6,
):

    if (
        not np.isfinite(tolerance)
        or tolerance <= 0
    ):

        raise ValueError(
            "Invalid coherence tolerance"
        )

    bottom = np.asarray(
        bottom,
        dtype=float,
    )

    aggregate = np.asarray(
        aggregate,
        dtype=float,
    )

    if bottom.shape != (
        hierarchy.matrix.shape[1],
    ):

        raise ValueError(
            "Bottom vector shape mismatch"
        )

    if aggregate.shape != (
        hierarchy.matrix.shape[0],
    ):

        raise ValueError(
            "Aggregate vector shape mismatch"
        )

    if (
        not np.isfinite(bottom).all()

        or not np.isfinite(aggregate).all()

        or (bottom < 0).any()

        or (aggregate < 0).any()
    ):

        raise ValueError(
            "Invalid reconciled forecasts"
        )

    expected = hierarchy.matrix @ bottom

    error = np.abs(
        expected - aggregate
    )

    if (error > tolerance).any():

        raise ValueError(
            "Incoherent forecast hierarchy"
        )

    return {
        "maximum_coherence_error":
            float(error.max()),

        "coherent": True,
    }


def validate_aggregate_report(
    forecasts,
    aggregates,
    tolerance=1e-6,
):

    expected = BottomUpReconciler().aggregate(
        forecasts
    )

    keys = [
        "Origin",
        "Target_Date",
        "Horizon",
        "Node_ID",
    ]

    if aggregates.duplicated(keys).any():

        raise ValueError(
            "Duplicate aggregate keys"
        )

    merged = expected[
        keys + ["Point_Forecast"]
    ].merge(

        aggregates[
            keys + ["Point_Forecast"]
        ],

        on=keys,

        how="outer",

        suffixes=(
            "_expected",
            "_actual",
        ),

        indicator=True,

        validate="one_to_one",
    )

    if not merged["_merge"].eq(
        "both"
    ).all():

        raise ValueError(
            "Aggregate key mismatch"
        )

    expected_values = merged[
        "Point_Forecast_expected"
    ].to_numpy(dtype=float)

    actual_values = merged[
        "Point_Forecast_actual"
    ].to_numpy(dtype=float)

    if not np.allclose(
        expected_values,

        actual_values,

        atol=tolerance,

        rtol=0,

        equal_nan=True,
    ):

        raise ValueError(
            "Aggregate forecasts are incoherent"
        )

    return True
