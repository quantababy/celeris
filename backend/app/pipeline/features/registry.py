
import pandas as pd

from app.pipeline.features.leakage import (
    LeakageValidator,
)


class FeatureRegistry:

    def __init__(self):

        self.columns = None
        self.types = None

    @staticmethod
    def logical_type(series):

        if pd.api.types.is_numeric_dtype(
            series.dtype
        ):
            return "numeric"

        return "categorical"

    def register(self, frame):

        columns = (
            LeakageValidator.feature_columns(
                frame
            )
        )

        types = {
            column: self.logical_type(
                frame[column]
            )
            for column in columns
        }

        if self.columns is None:

            self.columns = columns
            self.types = types

        else:

            if set(columns) != set(
                self.columns
            ):

                missing = set(
                    self.columns
                ) - set(columns)

                extra = set(columns) - set(
                    self.columns
                )

                raise ValueError(
                    f"Feature schema mismatch: "
                    f"missing={sorted(missing)}, "
                    f"extra={sorted(extra)}"
                )

            for column in columns:

                if types[column] != self.types[column]:

                    # An entirely missing column can
                    # have a different inferred dtype.
                    if not frame[column].isna().all():

                        raise ValueError(
                            f"Feature type changed: {column}"
                        )

        return self.columns

    def align(self, frame):

        self.register(frame)

        result = frame.copy()

        metadata = [
            column
            for column in result
            if column not in self.columns
        ]

        for column in self.columns:

            if self.types[column] == "numeric":

                result[column] = pd.to_numeric(
                    result[column],
                    errors="raise",
                ).astype("Float64")

            else:

                result[column] = (
                    result[column].astype("string")
                )

        return result[
            metadata + self.columns
        ]

    def export(self):

        columns = self.columns or []

        return {
            "feature_count": len(columns),

            "features": [
                {
                    "name": column,
                    "type": self.types[column],
                }
                for column in columns
            ],
        }
