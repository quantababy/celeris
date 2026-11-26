
import numpy as np
import pandas as pd

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    validate_predictions,
)


class ForecastEnsemble:

    def __init__(
        self,
        weights,
        minimum_available_models=2,
    ):

        if not weights:

            raise ValueError(
                "Ensemble requires model weights"
            )

        if minimum_available_models < 1:

            raise ValueError(
                "Invalid minimum model count"
            )

        self.weights = {
            str(model): float(weight)

            for model, weight in weights.items()
        }

        if any(
            not np.isfinite(weight)
            or weight <= 0

            for weight in self.weights.values()
        ):

            raise ValueError(
                "Weights must be finite and positive"
            )

        if minimum_available_models > len(
            self.weights
        ):

            raise ValueError(
                "Minimum model count exceeds portfolio"
            )

        if "ensemble" in self.weights:

            raise ValueError(
                "Recursive ensemble not allowed"
            )

        self.minimum_models = (
            minimum_available_models
        )

    def predict(self, candidates):

        validate_predictions(
            candidates
        )

        records = []

        for key, group in candidates.groupby(
            FORECAST_KEYS,
            sort=False,
            dropna=False,
        ):

            values = group.loc[
                group["Model"].isin(
                    self.weights
                )
                & group["Prediction"].notna()
            ].copy()

            prediction = np.nan

            method = "unavailable"

            names = []

            if len(values) >= self.minimum_models:

                
                weights = (
                    values["Model"]
                    .map(self.weights)
                    .to_numpy(dtype=float, copy=True)
                )

                predictions = (
                    values["Prediction"]
                    .to_numpy(dtype=float)
                )

                # Normalize without mutating the source array.
                weights = weights / weights.max()


                prediction = float(
                    np.average(
                        predictions,
                        weights=weights,
                    )
                )

                method = "weighted_mean"

                names = (
                    values["Model"]
                    .sort_values()
                    .tolist()
                )

            records.append({
                **dict(
                    zip(
                        FORECAST_KEYS,
                        key,
                    )
                ),

                "Model": "ensemble",

                "Prediction": prediction,

                "Method": method,

                "Contributing_Models":
                    "|".join(names),

                "Contributing_Model_Count":
                    len(names),
            })

        result = pd.DataFrame(
            records,

            columns=[
                *FORECAST_KEYS,
                "Model",
                "Prediction",
                "Method",
                "Contributing_Models",
                "Contributing_Model_Count",
            ],
        )

        validate_predictions(result)

        return result
