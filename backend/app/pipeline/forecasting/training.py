
from pathlib import Path
from time import perf_counter

import numpy as np
import pandas as pd
import yaml

from app.core.config import settings

from app.pipeline.features.leakage import (
    LeakageValidator,
)

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    prepare_forecast_keys,
    validate_predictions,
    month_start,
)

from app.pipeline.forecasting.preprocessing import (
    FeaturePreprocessor,
)

from app.pipeline.forecasting.tweedie import (
    TweedieForecaster,
)

from app.pipeline.forecasting.hurdle import (
    HurdleForecaster,
)

from app.pipeline.forecasting.coldstart import (
    ColdStartForecaster,
)


class MLForecastEngine:

    def __init__(
        self,
        config=None,
        config_path=None,
    ):

        if config is None:

            path = Path(
                config_path
                or settings.BASE_DIR
                / "config"
                / "forecasting.yaml"
            )

            config = yaml.safe_load(
                path.read_text(
                    encoding="utf-8"
                )
            )

        self.config = config

        ml = config.get(
            "machine_learning", {}
        )

        common = {
            "random_seed": ml.get(
                "random_seed", 42
            ),

            "num_threads": ml.get(
                "num_threads", 4
            ),

            "device_type": ml.get(
                "device_type", "cpu"
            ),
        }

        self.minimum_rows = ml.get(
            "minimum_training_rows", 100
        )

        self.maximum_rows = ml.get(
            "maximum_training_rows", 4000000
        )

        self.horizon = config.get(
            "forecast", {}
        ).get(
            "horizon", 19
        )

        if not (
            1 <= self.minimum_rows
            <= self.maximum_rows
        ):

            raise ValueError(
                "Invalid training row limits"
            )

        self.validator = LeakageValidator(
            horizon=self.horizon
        )

        self.preprocessor = FeaturePreprocessor(
            **ml.get(
                "preprocessing", {}
            )
        )

        self.tweedie = TweedieForecaster(
            **common,

            **ml.get(
                "tweedie", {}
            ),
        )

        self.hurdle = HurdleForecaster(
            **common,

            **ml.get(
                "hurdle", {}
            ),
        )

        self.coldstart = ColdStartForecaster(
            **ml.get(
                "coldstart", {}
            )
        )

        self.training_cutoff = None

        self.summary = {}

        self.fitted = False

    def fit(
        self,
        training,
        as_of,
        registry=None,
    ):

        self.fitted = False

        cutoff = month_start(as_of)

        self.validator.validate(
            training,
            training_as_of=cutoff,
        )

        if not (
            self.minimum_rows <= len(training)
            <= self.maximum_rows
        ):

            raise ValueError(
                "Training dataset outside row limits"
            )

        start = perf_counter()

        ordered = training.sort_values(
            FORECAST_KEYS,
            kind="stable",
        ).reset_index(drop=True)

        X = self.preprocessor.fit_transform(
            ordered,
            registry=registry,
        )

        y = pd.to_numeric(
            ordered["Target"],
            errors="raise",
        ).to_numpy(
            dtype=float,
            na_value=np.nan,
        )

        categorical = (
            self.preprocessor
            .categorical_indices
        )

        tweedie_start = perf_counter()

        self.tweedie.fit(
            X,
            y,
            categorical_indices=categorical,
        )

        tweedie_seconds = (
            perf_counter() - tweedie_start
        )

        hurdle_start = perf_counter()

        self.hurdle.fit(
            X,
            y,
            categorical_indices=categorical,
        )

        hurdle_seconds = (
            perf_counter() - hurdle_start
        )

        self.training_cutoff = cutoff

        self.fitted = True

        self.summary = {
            "training_rows": len(training),

            "features": X.shape[1],

            "matrix_bytes": X.nbytes,

            "categorical_features":
                len(categorical),

            "positive_targets": int(
                (y > 0).sum()
            ),

            "zero_targets": int(
                (y == 0).sum()
            ),

            "training_cutoff": str(
                cutoff.date()
            ),

            "tweedie_seconds": (
                tweedie_seconds
            ),

            "hurdle_seconds": (
                hurdle_seconds
            ),

            "total_seconds": (
                perf_counter() - start
            ),
        }

        return self

    def predict(self, inference):

        if not self.fitted:

            raise RuntimeError(
                "ML engine not fitted"
            )

        self.validator.validate(
            inference
        )

        frame = prepare_forecast_keys(
            inference,
            maximum_horizon=self.horizon,
        )

        if frame["Origin"].lt(
            self.training_cutoff
        ).any():

            raise ValueError(
                "Model was trained after "
                "the inference origin"
            )

        X = self.preprocessor.transform(
            frame
        )

        predictions = {
            "lightgbm_tweedie":
                self.tweedie.predict(X),

            "lightgbm_hurdle":
                self.hurdle.predict(X),
        }

        frames = []

        for name, values in predictions.items():

            result = frame[
                FORECAST_KEYS
            ].copy()

            result["Model"] = name

            result["Prediction"] = values

            result["Method"] = name

            frames.append(result)

        frames.append(
            self.coldstart.predict(frame)
        )

        result = pd.concat(
            frames,
            ignore_index=True,
        )

        validate_predictions(result)

        return result
