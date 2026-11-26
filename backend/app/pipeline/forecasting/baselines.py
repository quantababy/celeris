
import numpy as np
import pandas as pd


def clean_values(history):

    values = np.asarray(
        history,
        dtype=float,
    )

    return values[
        np.isfinite(values)
        & (values >= 0)
    ]


def naive(history):

    values = clean_values(history)

    if not len(values):
        return np.nan

    return float(values[-1])


def historical_mean(
    history,
    window=12,
    minimum_observations=3,
):

    if window < 1:
        raise ValueError("Invalid mean window")

    if not 1 <= minimum_observations <= window:
        raise ValueError(
            "Invalid minimum observations"
        )

    values = clean_values(
        history.iloc[-window:]
    )

    if len(values) < minimum_observations:
        return np.nan

    return float(values.mean())


def seasonal_reference(
    history: pd.Series,
    target,
    season_length=12,
):

    if season_length < 1:
        raise ValueError(
            "Invalid season length"
        )

    if history.empty:

        return np.nan, 0

    target = pd.Timestamp(target)

    reference = target - pd.DateOffset(
        months=season_length
    )

    cycles = 1

    cutoff = history.index.max()

    # For horizons longer than one season,
    # move back to an available historical cycle.
    while reference > cutoff:

        reference -= pd.DateOffset(
            months=season_length
        )

        cycles += 1

    # Search earlier seasonal observations if
    # the most recent matching month is unknown.
    while reference >= history.index.min():

        value = history.get(
            reference,
            np.nan,
        )

        if (
            pd.notna(value)
            and np.isfinite(value)
            and value >= 0
        ):

            return float(value), cycles

        reference -= pd.DateOffset(
            months=season_length
        )

        cycles += 1

    return np.nan, 0


def seasonal_naive(
    history,
    target,
    season_length=12,
):

    value, _ = seasonal_reference(
        history,
        target,
        season_length,
    )

    return value


def annual_growth(
    history,
    season_length=12,
    trend_window=24,
    minimum_pairs=6,
    maximum_growth=0.50,
):

    if season_length < 1:
        raise ValueError("Invalid season length")

    if not 1 <= minimum_pairs <= trend_window:
        raise ValueError(
            "Invalid trend pair requirements"
        )

    if not 0 <= maximum_growth < 1:
        raise ValueError(
            "Invalid annual growth bound"
        )

    current = history.astype(float)

    previous = current.shift(
        season_length
    )

    valid = (
        np.isfinite(current)
        & np.isfinite(previous)
        & current.ge(0)
        & previous.gt(0)
    )

    growth = (
        current / previous.where(valid) - 1
    ).where(valid)

    growth = growth.iloc[
        -trend_window:
    ].dropna()

    if len(growth) < minimum_pairs:
        return np.nan

    estimate = float(
        growth.median()
    )

    return float(
        np.clip(
            estimate,
            -maximum_growth,
            maximum_growth,
        )
    )


def seasonal_trend(
    history,
    target,
    season_length=12,
    trend_window=24,
    minimum_pairs=6,
    maximum_growth=0.50,
):

    baseline, cycles = seasonal_reference(
        history,
        target,
        season_length,
    )

    if not np.isfinite(baseline):
        return np.nan

    valid = clean_values(history)

    if len(valid) and np.all(valid == 0):
        return 0.0

    growth = annual_growth(
        history,
        season_length=season_length,
        trend_window=trend_window,
        minimum_pairs=minimum_pairs,
        maximum_growth=maximum_growth,
    )

    if not np.isfinite(growth):
        return np.nan

    prediction = baseline * (
        1 + growth
    ) ** cycles

    return float(
        max(0, prediction)
    )
