
import numpy as np
import pandas as pd

from app.pipeline.anomalies.statistical import (
    prepare_grid,
    SERIES_KEYS,
)

from app.pipeline.anomalies.taxonomy import (
    AnomalyType,
)


class SeasonalDetector:

    def __init__(
        self,
        period: int = 12,
        maximum_history_years: int = 5,
        minimum_seasonal_observations: int = 3,
        relative_deviation_threshold: float = 0.50,
        minimum_absolute_deviation: float = 5.0,
    ):

        if period != 12:

            raise ValueError(
                "This detector supports monthly annual seasonality"
            )

        if minimum_seasonal_observations < 1:

            raise ValueError(
                "Minimum observations must be positive"
            )

        if (
            maximum_history_years
            < minimum_seasonal_observations
        ):

            raise ValueError(
                "Insufficient configured seasonal lookback"
            )

        if relative_deviation_threshold <= 0:

            raise ValueError(
                "Relative threshold must be positive"
            )

        self.period = period

        self.maximum_history_years = (
            maximum_history_years
        )

        self.minimum_observations = (
            minimum_seasonal_observations
        )

        self.relative_threshold = (
            relative_deviation_threshold
        )

        self.minimum_absolute = (
            minimum_absolute_deviation
        )

    def evaluate(
        self,
        observed: float,
        historical_values,
    ) -> dict:

        values = np.asarray(
            historical_values,
            dtype=float,
        )

        values = values[
            np.isfinite(values)
            & (values >= 0)
        ]

        result = {
            "seasonal_baseline": None,
            "seasonal_observations": len(values),
            "seasonal_relative_deviation": None,
            "seasonal_detected": False,
            "seasonal_direction": None,
            "seasonal_anomaly_type": None,
            "seasonal_score": 0.0,
        }

        if (
            len(values) < self.minimum_observations
            or not np.isfinite(observed)
            or observed < 0
        ):

            return result

        baseline = float(
            np.median(values)
        )

        delta = observed - baseline

        absolute = abs(delta)

        relative = (
            delta / baseline
            if baseline > 0
            else None
        )

        detected = (
            absolute >= self.minimum_absolute
            and (
                relative is None
                or abs(relative) >= self.relative_threshold
            )
        )

        score = 0.0

        if detected:

            magnitude = (
                abs(relative) / self.relative_threshold
                if relative is not None
                else absolute / max(
                    self.minimum_absolute,
                    1e-12,
                )
            )

            score = min(
                1.0,
                max(0.5, magnitude / 3.0),
            )

        result.update({
            "seasonal_baseline": baseline,
            "seasonal_relative_deviation": relative,
            "seasonal_detected": detected,
            "seasonal_direction": (
                "above"
                if detected and delta > 0
                else "below"
                if detected
                else None
            ),
            "seasonal_anomaly_type": (
                AnomalyType.SEASONAL_DEVIATION.value
                if detected
                else None
            ),
            "seasonal_score": score,
        })

        return result

    def detect(
        self,
        dataframe: pd.DataFrame,
    ) -> pd.DataFrame:

        result = prepare_grid(dataframe)

        evidence = []

        for _, group in result.groupby(
            SERIES_KEYS,
            sort=False,
        ):

            historical = {}

            for _, row in group.iterrows():

                date = row["Date"]

                observations = []

                for year in range(
                    1,
                    self.maximum_history_years + 1,
                ):

                    previous = (
                        date - pd.DateOffset(
                            years=year
                        )
                    )

                    if previous in historical:

                        observations.append(
                            historical[previous]
                        )

                observed = (
                    float(row["Units_Observed"])
                    if row["_eligible"]
                    else float("nan")
                )

                item = self.evaluate(
                    observed,
                    observations,
                )

                evidence.append(item)

                # Add current observation only
                # after its anomaly score is computed.
                if row["_eligible"]:

                    historical[date] = observed

        columns = list(
            self.evaluate(
                float("nan"), []
            ).keys()
        )

        frame = pd.DataFrame(
            evidence,
            columns=columns,
            index=result.index,
        )

        return pd.concat(
            [
                result.drop(columns="_eligible"),
                frame,
            ],
            axis=1,
        )
