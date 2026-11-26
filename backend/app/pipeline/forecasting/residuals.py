
import numpy as np
import pandas as pd

from app.pipeline.forecasting.selection import (
    mature_evidence,
)


RESIDUAL_LEVELS = (
    (
        "series_horizon",
        ["SKU_ID", "Region", "Horizon_Band"],
    ),
    (
        "demand_horizon",
        ["Demand_Class", "Horizon_Band"],
    ),
    (
        "family_horizon",
        ["Product_Family", "Horizon_Band"],
    ),
    (
        "horizon",
        ["Horizon_Band"],
    ),
    (
        "portfolio",
        [],
    ),
)


class ResidualCalibrator:

    def __init__(
        self,
        minimum_observations=30,
        minimum_origins=2,
    ):

        if min(
            minimum_observations,
            minimum_origins,
        ) < 1:

            raise ValueError(
                "Invalid residual thresholds"
            )

        self.minimum_observations = (
            minimum_observations
        )

        self.minimum_origins = (
            minimum_origins
        )

        self.tables = {}
        self.as_of = None

    def summarize(self, frame):

        if (
            len(frame)
            < self.minimum_observations

            or frame["Origin"].nunique()
            < self.minimum_origins
        ):

            return None

        residuals = frame[
            "Residual"
        ].to_numpy(dtype=float)

        quantiles = np.quantile(
            residuals,
            [0.1, 0.5, 0.9],
        )

        return {
            "quantiles": quantiles,

            "observations": len(frame),

            "origins": int(
                frame["Origin"].nunique()
            ),
        }

    def fit(
        self,
        scored,
        as_of,
        model="selected_policy",
    ):

        self.as_of = pd.Timestamp(
            as_of
        ).to_period("M").to_timestamp()

        evidence = mature_evidence(
            scored,
            self.as_of,
        )

        evidence = evidence.loc[
            evidence["Model"].eq(model)
        ].copy()

        predictions = pd.to_numeric(
            evidence["Prediction"],
            errors="raise",
        )

        evidence = evidence.loc[
            np.isfinite(predictions)
            & predictions.ge(0)
        ].copy()

        keys = [
            "Origin",
            "Target_Date",
            "SKU_ID",
            "Region",
            "Horizon",
        ]

        if evidence.duplicated(keys).any():

            raise ValueError(
                "Duplicate residual observations"
            )

        evidence["Residual"] = (
            evidence["Actual"]
            - evidence["Prediction"]
        )

        self.tables = {}

        for level, columns in RESIDUAL_LEVELS:

            table = {}

            if columns:

                groups = evidence.groupby(
                    columns,
                    dropna=False,
                    sort=False,
                )

            else:

                groups = [((), evidence)]

            for key, group in groups:

                if not isinstance(key, tuple):

                    key = (key,)

                if any(
                    pd.isna(value)
                    for value in key
                ):

                    continue

                result = self.summarize(
                    group
                )

                if result is not None:

                    table[key] = result

            self.tables[level] = table

        return self

    def estimate(self, row):

        if self.as_of is None:

            raise RuntimeError(
                "Residual calibrator not fitted"
            )

        origin = pd.Timestamp(
            row["Origin"]
        ).to_period("M").to_timestamp()

        if origin != self.as_of:

            raise ValueError(
                "Residual calibration origin mismatch"
            )

        value = row["Prediction"]

        unavailable = {
            "P10": np.nan,
            "P50": np.nan,
            "P90": np.nan,

            "Calibration_Level": "unavailable",
            "Calibration_Observations": 0,
            "Calibration_Origins": 0,
        }

        if (
            pd.isna(value)
            or not np.isfinite(value)
            or value < 0
        ):

            return unavailable

        for level, columns in RESIDUAL_LEVELS:

            key = tuple(
                row.get(column)
                for column in columns
            )

            evidence = self.tables[
                level
            ].get(key)

            if evidence is None:

                continue

            quantiles = np.maximum(
                0,

                float(value)
                + evidence["quantiles"],
            )

            return {
                "P10": float(quantiles[0]),

                "P50": float(quantiles[1]),

                "P90": float(quantiles[2]),

                "Calibration_Level": level,

                "Calibration_Observations":
                    evidence["observations"],

                "Calibration_Origins":
                    evidence["origins"],
            }

        return unavailable

    def predict(self, candidates):

        estimates = [
            self.estimate(row)

            for row in candidates.to_dict(
                orient="records"
            )
        ]

        return pd.DataFrame(
            estimates,
            index=candidates.index,
        )
