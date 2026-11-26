
import numpy as np
import pandas as pd

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    validate_predictions,
)

from app.pipeline.forecasting.metrics import (
    point_metrics,
)

from app.pipeline.forecasting.selection import (
    mature_evidence,
)

from app.pipeline.forecasting.evaluation import (
    common_cohort,
)


def optimize_blend(
    scored,
    as_of,
    first="lightgbm_tweedie",
    second="lightgbm_hurdle",
    weight_grid=(0, 0.25, 0.5, 0.75, 1),
    minimum_observations=24,
    minimum_origins=2,
):

    if first == second:

        raise ValueError(
            "Blend requires different models"
        )

    weights = sorted(
        set(float(value) for value in weight_grid)
    )

    if (
        not weights

        or any(
            not np.isfinite(value)
            or not 0 <= value <= 1

            for value in weights
        )
    ):

        raise ValueError(
            "Invalid blend weights"
        )

    evidence = mature_evidence(
        scored,
        as_of,
    )

    shared = common_cohort(
        evidence,
        [first, second],
    )

    default = {
        "status": "insufficient_evidence",

        "weights": {
            first: 0.5,
            second: 0.5,
        },

        "observations": 0,
        "metric": None,
        "score": None,
    }

    if shared.empty:

        return default

    matrix = shared.pivot(
        index=FORECAST_KEYS,
        columns="Model",
        values="Prediction",
    )

    actual = shared.drop_duplicates(
        FORECAST_KEYS
    ).set_index(
        FORECAST_KEYS
    )["Actual"].reindex(
        matrix.index
    )

    if (
        len(matrix) < minimum_observations

        or matrix.index.get_level_values(
            "Origin"
        ).nunique() < minimum_origins
    ):

        return {
            **default,
            "observations": len(matrix),
        }

    records = []

    for weight in weights:

        prediction = (
            weight * matrix[first]

            + (1 - weight)
            * matrix[second]
        )

        metrics = point_metrics(
            actual,
            prediction,
        )

        metric = (
            "wape"
            if metrics["wape"] is not None
            else "mae"
        )

        records.append((
            metrics[metric],

            # Prefer more balanced weights
            # when measured errors are identical.
            abs(weight - 0.5),

            weight,
            metric,
        ))

    score, _, best, metric = min(
        records
    )

    return {
        "status": "optimized",

        "weights": {
            first: best,
            second: 1 - best,
        },

        "observations": len(matrix),

        "metric": metric,

        "score": float(score),
    }


def predict_blend(
    candidates,
    weights,
):

    validate_predictions(
        candidates
    )

    weights = {
        model: float(weight)

        for model, weight in weights.items()
    }

    if (
        not weights

        or any(
            not np.isfinite(weight)
            or weight < 0

            for weight in weights.values()
        )

        or sum(weights.values()) <= 0
    ):

        raise ValueError(
            "Invalid optimized weights"
        )

    keys = candidates[
        FORECAST_KEYS
    ].drop_duplicates()

    matrix = candidates.pivot(
        index=FORECAST_KEYS,
        columns="Model",
        values="Prediction",
    )

    active = [
        model

        for model, weight in weights.items()

        if weight > 0
    ]

    values = matrix.reindex(
        columns=active
    )

    normalized = np.asarray([
        weights[model]
        for model in active
    ])

    normalized /= normalized.sum()

    prediction = (
        values.to_numpy(dtype=float)
        @ normalized
    )

    result = matrix.index.to_frame(
        index=False
    )

    result["Prediction"] = prediction

    result["Model"] = "optimized_ml_blend"

    result["Method"] = np.where(
        np.isfinite(prediction),
        "historically_weighted_blend",
        "unavailable",
    )

    result = keys.merge(
        result,
        on=FORECAST_KEYS,
        how="left",
        validate="one_to_one",
    )

    validate_predictions(result)

    return result
