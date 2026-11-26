
import numpy as np


def arrays(actual, predicted):

    actual = np.asarray(
        actual,
        dtype=float,
    )

    predicted = np.asarray(
        predicted,
        dtype=float,
    )

    if (
        actual.ndim != 1
        or predicted.ndim != 1
        or actual.shape != predicted.shape
    ):

        raise ValueError(
            "Actual and predicted arrays must align"
        )

    return actual, predicted


def valid_pairs(actual, predicted):

    actual, predicted = arrays(
        actual,
        predicted,
    )

    actual_valid = (
        np.isfinite(actual)
        & (actual >= 0)
    )

    predicted_valid = (
        np.isfinite(predicted)
        & (predicted >= 0)
    )

    return (
        actual,
        predicted,
        actual_valid,
        actual_valid & predicted_valid,
    )


def mase_scale(
    history,
    season_length=12,
):

    if season_length < 1:
        raise ValueError(
            "Invalid seasonal period"
        )

    values = np.asarray(
        history,
        dtype=float,
    )

    if values.ndim != 1:
        raise ValueError(
            "History must be one-dimensional"
        )

    if len(values) <= season_length:
        return np.nan

    recent = values[season_length:]

    previous = values[:-season_length]

    valid = (
        np.isfinite(recent)
        & np.isfinite(previous)
        & (recent >= 0)
        & (previous >= 0)
    )

    if not valid.any():
        return np.nan

    scale = np.mean(
        np.abs(
            recent[valid] - previous[valid]
        )
    )

    if scale <= 0:
        return np.nan

    return float(scale)


def point_metrics(
    actual,
    predicted,
    scale=None,
):

    (
        actual,
        predicted,
        actual_valid,
        valid,
    ) = valid_pairs(
        actual,
        predicted,
    )

    eligible = int(
        actual_valid.sum()
    )

    scored = int(
        valid.sum()
    )

    result = {
        "eligible_observations": eligible,

        "scored_observations": scored,

        "coverage": (
            scored / eligible
            if eligible
            else None
        ),

        "mae": None,
        "rmse": None,
        "wape": None,
        "smape": None,
        "mase": None,

        "mase_scored_observations": 0,

        "bias_units": None,
        "bias_pct": None,
    }

    if not scored:
        return result

    a = actual[valid]
    p = predicted[valid]

    error = p - a

    absolute = np.abs(error)

    total = float(
        a.sum()
    )

    denominator = (
        np.abs(a) + np.abs(p)
    )

    symmetric = np.divide(
        200 * absolute,
        denominator,

        out=np.zeros_like(
            absolute
        ),

        where=denominator > 0,
    )

    result.update({
        "mae": float(
            absolute.mean()
        ),

        "rmse": float(
            np.sqrt(
                np.mean(error ** 2)
            )
        ),

        "smape": float(
            symmetric.mean()
        ),

        "bias_units": float(
            error.sum()
        ),
    })

    if total > 0:

        result["wape"] = float(
            absolute.sum() / total * 100
        )

        result["bias_pct"] = float(
            error.sum() / total * 100
        )

    if scale is not None:

        scales = np.asarray(
            scale,
            dtype=float,
        )

        if scales.ndim == 0:

            scales = np.full(
                actual.shape,
                scales,
            )

        if scales.shape != actual.shape:

            raise ValueError(
                "MASE scales must align with actuals"
            )

        scales = scales[valid]

        usable = (
            np.isfinite(scales)
            & (scales > 0)
        )

        if usable.any():

            result["mase"] = float(
                np.mean(
                    absolute[usable]
                    / scales[usable]
                )
            )

            result[
                "mase_scored_observations"
            ] = int(
                usable.sum()
            )

    return result


def pinball_loss(
    actual,
    predicted,
    quantile,
):

    if not 0 < quantile < 1:
        raise ValueError(
            "Quantile must be between zero and one"
        )

    actual, predicted, _, valid = (
        valid_pairs(
            actual,
            predicted,
        )
    )

    if not valid.any():
        return None

    error = (
        actual[valid]
        - predicted[valid]
    )

    return float(
        np.maximum(
            quantile * error,

            (quantile - 1) * error,
        ).mean()
    )


def interval_metrics(
    actual,
    lower,
    upper,
    nominal_coverage=0.80,
):

    if not 0 < nominal_coverage < 1:

        raise ValueError(
            "Invalid nominal coverage"
        )

    actual, lower = arrays(
        actual,
        lower,
    )

    _, upper = arrays(
        actual,
        upper,
    )

    actual_valid = (
        np.isfinite(actual)
        & (actual >= 0)
    )

    valid = (
        actual_valid
        & np.isfinite(lower)
        & np.isfinite(upper)
        & (lower >= 0)
        & (upper >= 0)
    )

    if (lower[valid] > upper[valid]).any():

        raise ValueError(
            "Crossing prediction interval"
        )

    eligible = int(
        actual_valid.sum()
    )

    scored = int(
        valid.sum()
    )

    result = {
        "eligible_observations": eligible,

        "scored_observations": scored,

        "availability_coverage": (
            scored / eligible
            if eligible
            else None
        ),

        "nominal_coverage": (
            nominal_coverage
        ),

        "empirical_coverage": None,

        "mean_interval_width": None,

        "interval_score": None,
    }

    if not scored:
        return result

    a = actual[valid]
    lo = lower[valid]
    hi = upper[valid]

    width = hi - lo

    alpha = (
        1 - nominal_coverage
    )

    score = (
        width
        + 2 / alpha
        * np.maximum(lo - a, 0)

        + 2 / alpha
        * np.maximum(a - hi, 0)
    )

    result.update({
        "empirical_coverage": float(
            np.mean(
                (a >= lo)
                & (a <= hi)
            )
        ),

        "mean_interval_width": float(
            width.mean()
        ),

        "interval_score": float(
            score.mean()
        ),
    })

    return result
