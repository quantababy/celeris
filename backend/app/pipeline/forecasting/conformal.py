
import math

import numpy as np
import pandas as pd

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    month_start,
)


def conformal_radius(
    actual,
    lower,
    upper,
    nominal_coverage=0.80,
):

    if not 0 < nominal_coverage < 1:

        raise ValueError(
            "Invalid nominal coverage"
        )

    a = np.asarray(actual, dtype=float)
    lo = np.asarray(lower, dtype=float)
    hi = np.asarray(upper, dtype=float)

    if (
        a.ndim != 1
        or a.shape != lo.shape
        or a.shape != hi.shape
    ):

        raise ValueError(
            "Calibration arrays must align"
        )

    valid = (
        np.isfinite(a)
        & np.isfinite(lo)
        & np.isfinite(hi)
        & (a >= 0)
        & (lo >= 0)
        & (hi >= 0)
    )

    a = a[valid]
    lo = lo[valid]
    hi = hi[valid]

    if (lo > hi).any():

        raise ValueError(
            "Crossing calibration intervals"
        )

    n = len(a)

    if not n:

        return None

    rank = math.ceil(
        (n + 1) * nominal_coverage
    )

    if rank > n:

        return None

    scores = np.maximum.reduce([
        lo - a,
        a - hi,
        np.zeros(n),
    ])

    return float(
        np.partition(
            scores,
            rank - 1,
        )[rank - 1]
    )


class ConformalCalibrator:

    def __init__(
        self,
        nominal_coverage=0.80,
        minimum_observations=30,
        minimum_origins=2,
    ):

        if not 0 < nominal_coverage < 1:

            raise ValueError(
                "Invalid nominal coverage"
            )

        if min(
            minimum_observations,
            minimum_origins,
        ) < 1:

            raise ValueError(
                "Invalid calibration thresholds"
            )

        self.coverage = nominal_coverage

        self.minimum_observations = (
            minimum_observations
        )

        self.minimum_origins = (
            minimum_origins
        )

        self.tables = {}
        self.as_of = None

    def summarize(self, frame):

        valid = frame.loc[
            frame[
                ["Actual", "P10", "P90"]
            ].notna().all(axis=1)
        ].copy()

        if (
            len(valid)
            < self.minimum_observations

            or valid["Origin"].nunique()
            < self.minimum_origins
        ):

            return None

        radius = conformal_radius(
            valid["Actual"],
            valid["P10"],
            valid["P90"],

            nominal_coverage=self.coverage,
        )

        if radius is None:

            return None

        return {
            "radius": radius,

            "observations": len(valid),

            "origins": int(
                valid["Origin"].nunique()
            ),
        }

    def fit(
        self,
        scored,
        as_of,
    ):

        self.as_of = month_start(as_of)

        prior = scored.loc[
            pd.to_datetime(
                scored["Origin"]
            ).lt(self.as_of)

            & pd.to_datetime(
                scored["Label_Available_Date"]
            ).le(self.as_of)
        ].copy()

        prior = prior.loc[
            prior[
                ["Actual", "P10", "P90"]
            ].apply(
                pd.to_numeric,
                errors="raise",
            ).apply(
                np.isfinite
            ).all(axis=1)

            & prior["Actual"].ge(0)
            & prior["P10"].ge(0)
            & prior["P90"].ge(0)
        ]

        if prior.duplicated(
            FORECAST_KEYS
        ).any():

            raise ValueError(
                "Duplicate conformal evidence"
            )

        self.tables = {}

        for band, group in prior.groupby(
            "Horizon_Band"
        ):

            result = self.summarize(
                group
            )

            if result is not None:

                self.tables[band] = result

        self.tables["portfolio"] = (
            self.summarize(prior)
        )

        return self

    def apply(self, frame):

        if self.as_of is None:

            raise RuntimeError(
                "Conformal calibrator not fitted"
            )

        result = frame.copy()

        if not pd.to_datetime(
            result["Origin"]
        ).eq(self.as_of).all():

            raise ValueError(
                "Conformal origin mismatch"
            )

        result["Conformal_Radius"] = np.nan

        result["Conformal_Status"] = (
            "insufficient_evidence"
        )

        result["Conformal_Observations"] = 0

        result["Conformal_Origins"] = 0

        for index, row in result.iterrows():

            if pd.isna(
                row["P10"]
            ) or pd.isna(row["P90"]):

                continue

            evidence = self.tables.get(
                row["Horizon_Band"]
            )

            if evidence is None:

                evidence = self.tables.get(
                    "portfolio"
                )

            if evidence is None:

                continue

            radius = evidence["radius"]

            result.at[index, "P10"] = max(
                0,
                row["P10"] - radius,
            )

            result.at[index, "P90"] = (
                row["P90"] + radius
            )

            result.at[
                index,
                "Conformal_Radius",
            ] = radius

            result.at[
                index,
                "Conformal_Status",
            ] = "adjusted"

            result.at[
                index,
                "Conformal_Observations",
            ] = evidence["observations"]

            result.at[
                index,
                "Conformal_Origins",
            ] = evidence["origins"]

        return result
