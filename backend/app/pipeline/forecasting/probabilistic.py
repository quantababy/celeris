
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from app.core.config import settings

from app.pipeline.features.leakage import (
    LeakageValidator,
)

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    month_start,
    prepare_forecast_keys,
    validate_predictions,
)

from app.pipeline.forecasting.preprocessing import (
    FeaturePreprocessor,
)

from app.pipeline.forecasting.quantile import (
    QuantileForecaster,
)

from app.pipeline.forecasting.hurdle import (
    HurdleForecaster,
)

from app.pipeline.forecasting.residuals import (
    ResidualCalibrator,
)

from app.pipeline.forecasting.segmentation import (
    attach_segments,
)

from app.pipeline.forecasting.validation import (
    repair_quantiles,
    validate_probabilistic,
)


class ProbabilisticForecastEngine:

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

        probability = config.get(
            "probabilistic", {}
        )

        common = {
            "random_seed": ml.get(
                "random_seed", 42
            ),

            "num_threads": ml.get(
                "num_threads", 4
            ),
        }

        self.minimum_rows = ml.get(
            "minimum_training_rows", 100
        )

        self.maximum_rows = ml.get(
            "maximum_training_rows", 4000000
        )

        self.preprocessor = FeaturePreprocessor(
            **ml.get(
                "preprocessing", {}
            )
        )

        self.quantile = QuantileForecaster(
            **common,

            **probability.get(
                "quantile_model", {}
            ),
        )

        self.hurdle = HurdleForecaster(
            **common,

            **ml.get(
                "hurdle", {}
            ),
        )

        self.residual_config = probability.get(
            "residuals", {}
        )

        self.validator = LeakageValidator(
            horizon=19
        )

        self.training_cutoff = None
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
            self.minimum_rows
            <= len(training)
            <= self.maximum_rows
        ):

            raise ValueError(
                "Training rows outside allowed limits"
            )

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

        indices = (
            self.preprocessor
            .categorical_indices
        )

        self.quantile.fit(
            X, y,
            categorical_indices=indices,
        )

        self.hurdle.fit(
            X, y,
            categorical_indices=indices,
        )

        self.training_cutoff = cutoff

        self.fitted = True

        self.summary = {
            "training_rows": len(training),

            "feature_count": X.shape[1],

            "matrix_bytes": X.nbytes,

            "training_cutoff": str(
                cutoff.date()
            ),
        }

        return self

    def predict(
        self,
        inference,
        selected,
        historical_predictions=None,
        method="quantile_ml",
    ):

        if not self.fitted:

            raise RuntimeError(
                "Probabilistic engine not fitted"
            )

        if method not in {
            "quantile_ml",
            "empirical_residual",
        }:

            raise ValueError(
                "Unsupported quantile method"
            )

        self.validator.validate(
            inference
        )

        features = prepare_forecast_keys(
            inference
        )

        if not features["Origin"].eq(
            self.training_cutoff
        ).all():

            raise ValueError(
                "Probabilistic forecast origin mismatch"
            )

        validate_predictions(selected)

        if not selected["Model"].eq(
            "selected_policy"
        ).all():

            raise ValueError(
                "Selected-policy forecasts required"
            )

        if len(selected) != len(features):

            raise ValueError(
                "Point forecast key count mismatch"
            )

        points = features[
            FORECAST_KEYS
        ].merge(

            selected[
                [
                    *FORECAST_KEYS,
                    "Prediction",
                    "Method",
                ]
            ],

            on=FORECAST_KEYS,

            how="left",

            validate="one_to_one",

            indicator="_match",
        )

        if not points["_match"].eq(
            "both"
        ).all():

            raise ValueError(
                "Missing selected forecast keys"
            )

        points = points.drop(
            columns="_match"
        )

        X = self.preprocessor.transform(
            features
        )

        occurrence, _ = (
            self.hurdle.components(X)
        )

        result = points[
            FORECAST_KEYS
        ].copy()

        result["Point_Forecast"] = (
            points["Prediction"]
        )

        result["Point_Method"] = (
            points["Method"]
        )

        result["Zero_Probability"] = (
            1 - occurrence
        )

        result["Calibration_Level"] = (
            "not_applied"
        )

        result["Calibration_Observations"] = 0

        result["Calibration_Origins"] = 0

        if method == "quantile_ml":

            values = self.quantile.predict(
                X
            )

        else:

            if historical_predictions is None:

                raise ValueError(
                    "Historical residual evidence required"
                )

            boundaries = self.config.get(
                "backtesting", {}
            ).get(
                "selection", {}
            ).get(
                "horizon_boundaries",
                [3, 6, 12, 19],
            )

            candidate_rows = points.copy()

            candidate_rows["Model"] = (
                "selected_policy"
            )

            candidate_rows = attach_segments(
                candidate_rows,
                features,
                boundaries=boundaries,
            )

            calibrator = ResidualCalibrator(
                **self.residual_config
            ).fit(
                historical_predictions,
                as_of=self.training_cutoff,
            )

            evidence = calibrator.predict(
                candidate_rows
            )

            values = evidence[
                ["P10", "P50", "P90"]
            ].to_numpy(dtype=float)

            for column in [
                "Calibration_Level",
                "Calibration_Observations",
                "Calibration_Origins",
            ]:

                result[column] = (
                    evidence[column].to_numpy()
                )

        values, crossing = repair_quantiles(
            values
        )

        result[
            ["P10", "P50", "P90"]
        ] = values

        result["Quantile_Crossing"] = crossing

        result["Quantile_Method"] = np.where(
            np.isfinite(values).all(axis=1),

            method,

            "unavailable",
        )

        validate_probabilistic(result)

        return result
