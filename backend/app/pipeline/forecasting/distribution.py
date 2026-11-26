
import numpy as np


def hurdle_quantiles(
    occurrence_probability,
    positive_sizes,
    quantiles=(0.1, 0.5, 0.9),
    minimum_positive_observations=12,
):

    probability = float(
        occurrence_probability
    )

    if (
        not np.isfinite(probability)
        or not 0 <= probability <= 1
    ):

        raise ValueError(
            "Invalid occurrence probability"
        )

    levels = np.asarray(
        quantiles,
        dtype=float,
    )

    if (
        levels.ndim != 1
        or not len(levels)
        or not np.isfinite(levels).all()
        or (levels <= 0).any()
        or (levels >= 1).any()
        or (np.diff(levels) <= 0).any()
    ):

        raise ValueError(
            "Invalid quantile levels"
        )

    if minimum_positive_observations < 1:

        raise ValueError(
            "Invalid positive sample threshold"
        )

    sizes = np.asarray(
        positive_sizes,
        dtype=float,
    )

    if sizes.ndim != 1:

        raise ValueError(
            "Positive sizes must be one-dimensional"
        )

    sizes = sizes[
        np.isfinite(sizes)
        & (sizes > 0)
    ]

    result = np.zeros(
        len(levels),
        dtype=float,
    )

    if probability == 0:

        return result

    positive = levels > (
        1 - probability
    )

    if not positive.any():

        return result

    if len(sizes) < (
        minimum_positive_observations
    ):

        result[positive] = np.nan

        return result

    conditional = (
        levels[positive]
        - (1 - probability)
    ) / probability

    conditional = np.clip(
        conditional,
        0,
        1,
    )

    result[positive] = np.quantile(
        sizes,
        conditional,
        method="inverted_cdf",
    )

    return result


def scaled_positive_sizes(
    positive_sizes,
    expected_positive_size,
):

    expected = float(
        expected_positive_size
    )

    if (
        not np.isfinite(expected)
        or expected <= 0
    ):

        return np.empty(0)

    values = np.asarray(
        positive_sizes,
        dtype=float,
    )

    values = values[
        np.isfinite(values)
        & (values > 0)
    ]

    if not len(values):

        return values

    scale = values.mean()

    result = values / scale * expected

    if not np.isfinite(result).all():

        raise ValueError(
            "Invalid scaled positive sizes"
        )

    return result
