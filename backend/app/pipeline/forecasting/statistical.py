
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from app.core.config import settings

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    ForecastHistory,
    prepare_forecast_keys,
    validate_predictions,
)

from app.pipeline.forecasting.baselines import (
    naive,
    historical_mean,
    seasonal_naive,
    seasonal_trend,
)

from app.pipeline.forecasting.intermittent import (
    IntermittentForecaster,
)


MODELS = (
    "naive",
    "historical_mean",
    "seasonal_naive",
    "seasonal_trend",
    "croston",
    "croston_sba",
    "tsb",
)


class StatisticalForecastEngine:

    def __init__(
        self,
        config=None,
        config_path=None,
        availability=None,
        publication_delay_months=0,
    ):

        if config is None:

            path = Path(
                config_path
                or settings.BASE_DIR
                / "config"
                / "forecasting.yaml"
            )

            with path.open(
                encoding="utf-8"
            ) as file:

                config = yaml.safe_load(file)

        self.config = config

        forecast = config.get(
            "forecast", {}
        )

        self.horizon = forecast.get(
            "horizon", 19
        )

        self.season_length = forecast.get(
            "season_length", 12
        )

        if min(
            self.horizon,
            self.season_length,
        ) < 1:

            raise ValueError(
                "Invalid forecasting configuration"
            )

        if publication_delay_months < 0:

            raise ValueError(
                "Invalid publication delay"
            )

        self.delay = publication_delay_months

        self.availability = (
            availability or {}
        )

        self.models = tuple(
            config.get(
                "models", {}
            ).get(
                "enabled", MODELS
            )
        )

        if (
            not self.models
            or len(set(self.models))
            != len(self.models)
            or not set(self.models).issubset(MODELS)
        ):

            raise ValueError(
                "Invalid enabled models"
            )

        self.history_config = config.get(
            "history", {}
        )

        self.intermittent = (
            IntermittentForecaster(
                **config.get(
                    "intermittent", {}
                )
            )
        )

    def constant_predictions(
        self,
        history,
    ):

        config = self.history_config

        return {
            "naive": naive(history),

            "historical_mean": historical_mean(
                history,

                window=config.get(
                    "mean_window", 12
                ),

                minimum_observations=config.get(
                    "minimum_mean_observations", 3
                ),
            ),

            "croston": self.intermittent.croston(
                history
            ),

            "croston_sba": self.intermittent.sba(
                history
            ),

            "tsb": self.intermittent.tsb(
                history
            ),
        }

    def predictions_for_target(
        self,
        history,
        target,
        constants,
    ):

        config = self.history_config

        predictions = {
            **constants,

            "seasonal_naive": seasonal_naive(
                history,
                target,
                season_length=self.season_length,
            ),

            "seasonal_trend": seasonal_trend(
                history,
                target,

                season_length=self.season_length,

                trend_window=config.get(
                    "trend_window", 24
                ),

                minimum_pairs=config.get(
                    "minimum_trend_pairs", 6
                ),

                maximum_growth=config.get(
                    "maximum_annual_growth", 0.50
                ),
            ),
        }

        return predictions

    @staticmethod
    def resolve(
        model,
        predictions,
        allow_fallback=False,
    ):

        value = predictions[model]

        if np.isfinite(value):

            return float(value), model

        if allow_fallback:

            candidates = (
                ["seasonal_naive", "naive"]
                if model == "seasonal_trend"
                else ["historical_mean", "naive"]
            )

            for candidate in candidates:

                if candidate == model:
                    continue

                alternative = predictions[
                    candidate
                ]

                if np.isfinite(alternative):

                    return (
                        float(alternative),
                        f"fallback_{candidate}",
                    )

        return np.nan, "unavailable"

    def predict(
        self,
        history: pd.DataFrame,
        forecast_keys: pd.DataFrame,
        allow_fallback=False,
    ) -> pd.DataFrame:

        keys = prepare_forecast_keys(
            forecast_keys,
            maximum_horizon=self.horizon,
        )

        history_store = ForecastHistory(
            history,
            availability=self.availability,
        )

        records = []

        grouped = keys.groupby(
            [
                "Origin",
                "SKU_ID",
                "Region",
            ],
            sort=False,
        )

        for (
            origin,
            sku,
            region,
        ), group in grouped:

            past = history_store.at(
                sku,
                region,
                origin,

                publication_delay_months=(
                    self.delay
                ),
            )

            cutoff = (
                origin - pd.DateOffset(
                    months=self.delay
                )
            )

            valid_months = int(
                past.notna().sum()
            )

            constants = (
                self.constant_predictions(
                    past
                )
            )

            for _, row in group.iterrows():

                target = row["Target_Date"]

                predictions = (
                    self.predictions_for_target(
                        past,
                        target,
                        constants,
                    )
                )

                for model in self.models:

                    value, method = self.resolve(
                        model,
                        predictions,
                        allow_fallback=allow_fallback,
                    )

                    records.append({
                        **{
                            column: row[column]
                            for column in FORECAST_KEYS
                        },

                        "Model": model,
                        "Prediction": value,
                        "Method": method,

                        "History_Cutoff": cutoff,

                        "Valid_History_Months":
                            valid_months,
                    })

        columns = [
            *FORECAST_KEYS,
            "Model",
            "Prediction",
            "Method",
            "History_Cutoff",
            "Valid_History_Months",
        ]

        result = pd.DataFrame(
            records,
            columns=columns,
        )

        validate_predictions(result)

        expected = (
            len(keys) * len(self.models)
        )

        if len(result) != expected:

            raise AssertionError(
                "Forecast row accounting mismatch"
            )

        return result
