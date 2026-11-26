
import numpy as np
import lightgbm as lgb

from app.pipeline.forecasting.tweedie import (
    validate_training_arrays,
)


QUANTILES = (0.1, 0.5, 0.9)


class QuantileForecaster:

    def __init__(
        self,
        random_seed=42,
        num_threads=4,
        **parameters,
    ):

        self.parameters = {
            "n_estimators": 300,
            "learning_rate": 0.05,
            "num_leaves": 31,
            "min_child_samples": 40,

            **parameters,

            "objective": "quantile",
            "random_state": random_seed,
            "n_jobs": num_threads,
            "device_type": "cpu",
            "deterministic": True,
            "force_col_wise": True,
            "verbosity": -1,
        }

        self.models = {}
        self.constants = {}
        self.n_features = None
        self.fitted = False

    def fit(
        self,
        X,
        y,
        categorical_indices=None,
    ):

        self.fitted = False

        X, y = validate_training_arrays(
            X, y
        )

        self.models = {}
        self.constants = {}
        self.n_features = X.shape[1]

        for q in QUANTILES:

            if np.all(y == y[0]):

                self.constants[q] = float(
                    y[0]
                )

                continue

            model = lgb.LGBMRegressor(
                **{
                    **self.parameters,
                    "alpha": q,
                }
            )

            model.fit(
                X,
                y,
                categorical_feature=(
                    categorical_indices or []
                ),
            )

            self.models[q] = model

        self.fitted = True

        return self

    def predict(self, X):

        if not self.fitted:

            raise RuntimeError(
                "Quantile model not fitted"
            )

        X = np.asarray(
            X,
            dtype=np.float32,
        )

        if (
            X.ndim != 2
            or X.shape[1] != self.n_features
            or np.isinf(X).any()
        ):

            raise ValueError(
                "Invalid inference matrix"
            )

        if not len(X):

            return np.empty((0, 3))

        columns = []

        for q in QUANTILES:

            if q in self.constants:

                prediction = np.full(
                    len(X),
                    self.constants[q],
                )

            else:

                prediction = (
                    self.models[q]
                    .booster_
                    .predict(X)
                )

            columns.append(prediction)

        result = np.column_stack(
            columns
        )

        if not np.isfinite(result).all():

            raise ValueError(
                "Nonfinite quantile predictions"
            )

        return np.maximum(
            result, 0
        )
