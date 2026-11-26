
import numpy as np


def paired_correlation(
    x,
    y,
    minimum_pairs=3,
):

    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)

    if x.ndim != 1 or y.ndim != 1:

        raise ValueError(
            "Correlation requires one-dimensional arrays"
        )

    if len(x) != len(y):

        raise ValueError(
            "Correlation arrays must align"
        )

    mask = (
        np.isfinite(x)
        & np.isfinite(y)
    )

    n = int(mask.sum())

    if n < minimum_pairs:

        return np.nan, n

    a = x[mask]
    b = y[mask]

    a = a - a.mean()
    b = b - b.mean()

    denominator = np.sqrt(
        np.dot(a, a)
        * np.dot(b, b)
    )

    if denominator <= 0:

        return np.nan, n

    correlation = (
        np.dot(a, b)
        / denominator
    )

    return float(
        np.clip(correlation, -1, 1)
    ), n


def circular_shift_test(
    x,
    y,
    minimum_pairs=36,
):

    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)

    observed, n = paired_correlation(
        x,
        y,
        minimum_pairs,
    )

    if not np.isfinite(observed):

        return {
            "correlation": np.nan,
            "pairs": n,
            "p_value": np.nan,
            "valid_shifts": 0,
        }

    extreme = 0
    valid = 0

    for shift in range(1, len(x)):

        shifted = np.roll(x, shift)

        correlation, _ = paired_correlation(
            shifted,
            y,
            minimum_pairs,
        )

        if not np.isfinite(correlation):
            continue

        valid += 1

        if (
            abs(correlation)
            >= abs(observed) - 1e-12
        ):

            extreme += 1

    p_value = (
        (extreme + 1) / (valid + 1)
        if valid
        else np.nan
    )

    return {
        "correlation": observed,
        "pairs": n,
        "p_value": p_value,
        "valid_shifts": valid,
    }


def adjust_pvalues(
    pvalues,
    method="by",
):

    if method not in {"bh", "by"}:

        raise ValueError(
            "Unsupported correction method"
        )

    values = np.asarray(
        pvalues,
        dtype=float,
    )

    if values.ndim != 1:

        raise ValueError(
            "Expected one-dimensional p-values"
        )

    result = np.full(
        values.shape,
        np.nan,
        dtype=float,
    )

    valid = np.isfinite(values)

    if not valid.any():

        return result

    p = values[valid]

    if (
        (p < 0).any()
        or (p > 1).any()
    ):

        raise ValueError(
            "P-values must be between zero and one"
        )

    m = len(p)

    order = np.argsort(
        p,
        kind="stable",
    )

    sorted_p = p[order]

    ranks = np.arange(
        1,
        m + 1,
        dtype=float,
    )

    dependency_factor = (
        np.sum(1 / ranks)
        if method == "by"
        else 1.0
    )

    adjusted = (
        sorted_p
        * m
        * dependency_factor
        / ranks
    )

    adjusted = np.minimum.accumulate(
        adjusted[::-1]
    )[::-1]

    adjusted = np.clip(
        adjusted,
        0,
        1,
    )

    restored = np.empty_like(
        adjusted
    )

    restored[order] = adjusted

    result[valid] = restored

    return result
