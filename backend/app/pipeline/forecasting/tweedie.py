
import numpy as np
import lightgbm as lgb


def validate_training_arrays(X, y):

    X = np.asarray(
        X,
        dtype=np.float32,
    )

    y = np.asarray(
        y,
        dtype=float,
    )

    if (
        X.ndim != 2
        or y.ndim != 1
        or len(X) != len(y)
        or not len(y)
        or X.shape[1] == 0
    ):

        raise ValueError(
            "Invalid training arrays"
        )

    if np.isinf(X).any():

        raise ValueError(
            "Infinite model features"
        )

    if (
        not np.isfinite(y).all()
        or (y < 0).any()
    ):

        raise ValueError(
            "Invalid demand targets"
        )

    return X, y


class TweedieForecaster:

    def __init__(
        self,
        variance_power=1.5,
        random_seed=42,
        num_threads=4,
        device_type="cpu",
        **parameters,
    ):

        if not 1 < variance_power < 2:

            raise ValueError(
                "Tweedie variance power must "
                "be between 1 and 2"
            )

        self.parameters = {
            "n_estimators": 400,
            "learning_rate": 0.05,
            "num_leaves": 31,
            "min_child_samples": 40,
            "verbosity": -1,

            **parameters,

            "objective": "tweedie",

            "tweedie_variance_power":
                variance_power,

            "random_state": random_seed,
            "n_jobs": num_threads,
            "device_type": device_type,

            "deterministic": (
                device_type == "cpu"
            ),

            "force_col_wise": True,
        }

        self.model = None
        self.constant = None
        self.fitted = False
        self.n_features = None

    def fit(
        self,
        X,
        y,
        categorical_indices=None,
    ):

        X, y = validate_training_arrays(
            X, y
        )

        self.model = None
        self.constant = None

        self.n_features = X.shape[1]

        if np.all(y == y[0]):

            self.constant = float(y[0])

        else:

            self.model = lgb.LGBMRegressor(
                **self.parameters
            )

            self.model.fit(
                X,
                y,

                categorical_feature=(
                    categorical_indices or []
                ),
            )

        self.fitted = True

        return self

    def predict(self, X):

        if not self.fitted:

            raise RuntimeError(
                "Tweedie model not fitted"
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
            return np.empty(0)

        if self.constant is not None:

            return np.full(
                len(X),
                self.constant,
                dtype=float,
            )

        prediction = (
            self.model.booster_.predict(X)
            if hasattr(self.model, "booster_")
            else self.model.predict(X)
        )

        prediction = np.asarray(
            prediction,
            dtype=float,
        )

        if not np.isfinite(prediction).all():

            raise ValueError(
                "Nonfinite Tweedie predictions"
            )

        return np.maximum(
            prediction, 0
        )
