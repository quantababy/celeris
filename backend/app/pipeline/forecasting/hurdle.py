
import numpy as np
import lightgbm as lgb

from app.pipeline.forecasting.tweedie import (
    validate_training_arrays,
)


class HurdleForecaster:

    def __init__(
        self,
        random_seed=42,
        num_threads=4,
        device_type="cpu",
        minimum_positive_rows=50,
        **parameters,
    ):

        if minimum_positive_rows < 1:

            raise ValueError(
                "Invalid positive sample threshold"
            )

        self.minimum_positive_rows = (
            minimum_positive_rows
        )

        self.parameters = {
            "n_estimators": 300,
            "learning_rate": 0.05,
            "num_leaves": 31,
            "min_child_samples": 40,
            "verbosity": -1,

            **parameters,

            "random_state": random_seed,
            "n_jobs": num_threads,
            "device_type": device_type,

            "deterministic": (
                device_type == "cpu"
            ),

            "force_col_wise": True,
        }

        self.classifier = None
        self.regressor = None

        self.constant_probability = None
        self.constant_size = None

        self.n_features = None
        self.fitted = False

    def fit(
        self,
        X,
        y,
        categorical_indices=None,
    ):

        X, y = validate_training_arrays(
            X, y
        )

        self.classifier = None
        self.regressor = None

        self.constant_probability = None
        self.constant_size = None

        self.n_features = X.shape[1]

        categories = (
            categorical_indices or []
        )

        occurrence = (
            y > 0
        ).astype(np.int8)

        positive = occurrence == 1

        if np.unique(occurrence).size == 1:

            self.constant_probability = float(
                occurrence[0]
            )

        else:

            self.classifier = (
                lgb.LGBMClassifier(
                    **{
                        **self.parameters,

                        "objective": "binary",
                    }
                )
            )

            self.classifier.fit(
                X,
                occurrence,
                categorical_feature=categories,
            )

        sizes = y[positive]

        if not len(sizes):

            self.constant_size = 0.0

        elif (
            len(sizes)
            < self.minimum_positive_rows

            or np.all(sizes == sizes[0])
        ):

            self.constant_size = float(
                sizes.mean()
            )

        else:

            self.regressor = (
                lgb.LGBMRegressor(
                    **{
                        **self.parameters,

                        "objective": "gamma",
                    }
                )
            )

            self.regressor.fit(
                X[positive],
                sizes,

                categorical_feature=categories,
            )

        self.fitted = True

        return self

    def components(self, X):

        if not self.fitted:

            raise RuntimeError(
                "Hurdle model not fitted"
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

            return (
                np.empty(0),
                np.empty(0),
            )

        if self.constant_probability is not None:

            probability = np.full(
                len(X),
                self.constant_probability,
            )

        else:

            booster = (
                self.classifier.booster_
                if hasattr(
                    self.classifier,
                    "booster_",
                )
                else self.classifier
            )

            probability = booster.predict(X)

        if self.constant_size is not None:

            size = np.full(
                len(X),
                self.constant_size,
            )

        else:

            booster = (
                self.regressor.booster_
                if hasattr(
                    self.regressor,
                    "booster_",
                )
                else self.regressor
            )

            size = booster.predict(X)

        probability = np.asarray(
            probability,
            dtype=float,
        )

        size = np.asarray(
            size,
            dtype=float,
        )

        if (
            not np.isfinite(probability).all()
            or not np.isfinite(size).all()
        ):

            raise ValueError(
                "Nonfinite hurdle components"
            )

        return (
            np.clip(probability, 0, 1),

            np.maximum(size, 0),
        )

    def predict(self, X):

        probability, size = (
            self.components(X)
        )

        result = probability * size

        if not np.isfinite(result).all():

            raise ValueError(
                "Nonfinite hurdle forecasts"
            )

        return result
