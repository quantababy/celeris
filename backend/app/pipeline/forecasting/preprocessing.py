
import numpy as np
import pandas as pd

from app.pipeline.features.leakage import (
    LeakageValidator,
)


class FeaturePreprocessor:

    def __init__(
        self,
        minimum_category_frequency=2,
    ):

        if minimum_category_frequency < 1:
            raise ValueError(
                "Invalid category frequency"
            )

        self.minimum_frequency = (
            minimum_category_frequency
        )

        self.columns = []
        self.types = {}
        self.categories = {}

        self.fitted = False

    def fit(self, frame, registry=None):

        if frame.empty:
            raise ValueError(
                "Empty preprocessing dataset"
            )

        if not frame.columns.is_unique:
            raise ValueError(
                "Duplicate feature columns"
            )

        available = (
            LeakageValidator.feature_columns(
                frame
            )
        )

        if registry is None:

            categorical = {
                "Product_Family",
                "demand_class",
                "lifecycle_stage",
            }

            registry = {
                "features": [
                    {
                        "name": column,
                        "type": (
                            "categorical"
                            if column in categorical
                            else "numeric"
                        ),
                    }
                    for column in available
                ]
            }

        definitions = registry["features"]

        names = [
            item["name"]
            for item in definitions
        ]

        if len(set(names)) != len(names):
            raise ValueError(
                "Duplicate registered features"
            )

        if set(names) != set(available):
            raise ValueError(
                "Feature registry mismatch"
            )

        self.columns = names

        self.types = {
            item["name"]: item["type"]
            for item in definitions
        }

        self.categories = {}

        for column in self.columns:

            kind = self.types[column]

            if kind == "numeric":
                continue

            if kind != "categorical":
                raise ValueError(
                    f"Unsupported feature type: {kind}"
                )

            values = (
                frame[column]
                .astype("string")
            )

            counts = values.value_counts()

            known = sorted(
                counts[
                    counts.ge(
                        self.minimum_frequency
                    )
                ].index.tolist()
            )

            self.categories[column] = {
                str(value): index

                for index, value in enumerate(
                    known
                )
            }

        self.fitted = True

        return self

    @property
    def categorical_indices(self):

        return [
            index

            for index, column in enumerate(
                self.columns
            )

            if self.types[column]
            == "categorical"
        ]

    def transform(self, frame):

        if not self.fitted:
            raise RuntimeError(
                "Preprocessor is not fitted"
            )

        if not frame.columns.is_unique:
            raise ValueError(
                "Duplicate feature columns"
            )

        available = (
            LeakageValidator.feature_columns(
                frame
            )
        )

        if set(available) != set(
            self.columns
        ):
            raise ValueError(
                "Inference feature schema mismatch"
            )

        matrix = np.empty(
            (len(frame), len(self.columns)),
            dtype=np.float32,
        )

        for index, column in enumerate(
            self.columns
        ):

            if self.types[column] == "numeric":

                values = pd.to_numeric(
                    frame[column],
                    errors="raise",
                ).to_numpy(
                    dtype=float,
                    na_value=np.nan,
                )

                if np.isinf(values).any():
                    raise ValueError(
                        f"Infinite feature: {column}"
                    )

                finite = values[
                    np.isfinite(values)
                ]

                if len(finite) and (
                    np.abs(finite).max()
                    > np.finfo(np.float32).max
                ):
                    raise ValueError(
                        f"Float32 overflow: {column}"
                    )

            else:

                values = (
                    frame[column]
                    .astype("string")
                    .map(
                        self.categories[column]
                    )
                    .to_numpy(
                        dtype=float,
                        na_value=np.nan,
                    )
                )

            matrix[:, index] = values

        return matrix

    def fit_transform(
        self,
        frame,
        registry=None,
    ):

        return self.fit(
            frame,
            registry,
        ).transform(frame)

    def export(self):

        if not self.fitted:
            raise RuntimeError(
                "Preprocessor is not fitted"
            )

        return {
            "columns": self.columns,
            "types": self.types,
            "categories": self.categories,

            "minimum_category_frequency":
                self.minimum_frequency,
        }

    @classmethod
    def restore(cls, state):

        instance = cls(
            minimum_category_frequency=state[
                "minimum_category_frequency"
            ]
        )

        instance.columns = state["columns"]

        instance.types = state["types"]

        instance.categories = state[
            "categories"
        ]

        instance.fitted = True

        return instance
