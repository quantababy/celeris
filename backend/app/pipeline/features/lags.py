
import pandas as pd

from app.pipeline.features.contracts import (
    SERIES_KEYS,
)


class LagFeatures:

    def __init__(
        self,
        periods=(1, 2, 3, 6, 9, 12, 18, 24, 36),
        publication_delay_months: int = 0,
    ):

        if not periods or any(
            not isinstance(period, int)
            or period < 1
            for period in periods
        ):

            raise ValueError(
                "Lag periods must be positive integers"
            )

        if len(set(periods)) != len(periods):

            raise ValueError(
                "Duplicate lag periods"
            )

        if publication_delay_months < 0:

            raise ValueError(
                "Publication delay cannot be negative"
            )

        self.periods = tuple(
            sorted(periods)
        )

        self.delay = (
            publication_delay_months
        )

    def transform(
        self,
        dataframe: pd.DataFrame,
    ) -> pd.DataFrame:

        result = dataframe.copy(deep=True)

        result = result.sort_values(
            [*SERIES_KEYS, "Date"]
        ).reset_index(drop=True)

        grouped = result.groupby(
            SERIES_KEYS,
            sort=False,
        )

        for period in self.periods:

            shift = (
                period - 1 + self.delay
            )

            name = f"lag_{period}"

            result[name] = grouped[
                "history_demand"
            ].shift(shift)

            result[f"{name}_available"] = (
                result[name].notna().astype("int8")
            )

        return result
