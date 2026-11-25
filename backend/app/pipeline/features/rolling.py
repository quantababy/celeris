
import math

import numpy as np
import pandas as pd

from app.pipeline.features.contracts import (
    SERIES_KEYS,
)


class RollingFeatures:

    def __init__(
        self,
        windows=(3, 6, 12, 24),
        minimum_coverage: float = 0.75,
        trend_windows=(6, 12, 24),
        publication_delay_months: int = 0,
    ):

        if not windows or any(
            not isinstance(window, int)
            or window < 2
            for window in windows
        ):

            raise ValueError(
                "Rolling windows must be integers >= 2"
            )

        if not 0 < minimum_coverage <= 1:

            raise ValueError(
                "Invalid minimum coverage"
            )

        if publication_delay_months < 0:

            raise ValueError(
                "Invalid publication delay"
            )

        if not set(trend_windows).issubset(
            set(windows)
        ):

            raise ValueError(
                "Trend windows must be rolling windows"
            )

        self.windows = tuple(
            sorted(set(windows))
        )

        self.coverage = minimum_coverage

        self.trend_windows = set(
            trend_windows
        )

        self.delay = publication_delay_months

    @staticmethod
    def slope(values) -> float:

        values = np.asarray(
            values,
            dtype=float,
        )

        positions = np.arange(
            len(values),
            dtype=float,
        )

        mask = np.isfinite(values)

        if mask.sum() < 2:
            return np.nan

        x = positions[mask]
        y = values[mask]

        x = x - x.mean()
        y = y - y.mean()

        denominator = np.dot(x, x)

        if denominator == 0:
            return np.nan

        return float(
            np.dot(x, y) / denominator
        )

    def transform(
        self,
        dataframe: pd.DataFrame,
    ) -> pd.DataFrame:

        result = dataframe.copy(deep=True)

        result = result.sort_values(
            [*SERIES_KEYS, "Date"]
        ).reset_index(drop=True)

        frames = []

        for _, group in result.groupby(
            SERIES_KEYS,
            sort=False,
        ):

            group = group.copy()

            demand = (
                group["history_demand"]
                .astype(float)
                .shift(self.delay)
            )

            for window in self.windows:

                prefix = f"rolling_{window}"

                minimum = max(
                    2,
                    math.ceil(
                        window * self.coverage
                    ),
                )

                rolling = demand.rolling(
                    window,
                    min_periods=minimum,
                )

                counts = demand.rolling(
                    window,
                    min_periods=1,
                ).count()

                group[f"{prefix}_count"] = (
                    counts.fillna(0)
                )

                group[f"{prefix}_coverage"] = (
                    counts.fillna(0) / window
                )

                group[f"{prefix}_mean"] = (
                    rolling.mean()
                )

                group[f"{prefix}_median"] = (
                    rolling.median()
                )

                group[f"{prefix}_std"] = (
                    rolling.std(ddof=0)
                )

                group[f"{prefix}_min"] = (
                    rolling.min()
                )

                group[f"{prefix}_max"] = (
                    rolling.max()
                )

                group[f"{prefix}_sum"] = (
                    rolling.sum()
                )

                mean = group[f"{prefix}_mean"]

                std = group[f"{prefix}_std"]

                group[f"{prefix}_cv"] = (
                    std / mean.where(mean > 0)
                )

                zero = (
                    demand.eq(0)
                    .astype(float)
                    .where(demand.notna())
                )

                positive = (
                    demand.gt(0)
                    .astype(float)
                    .where(demand.notna())
                )

                group[f"{prefix}_zero_rate"] = (
                    zero.rolling(
                        window,
                        min_periods=minimum,
                    ).mean()
                )

                group[f"{prefix}_positive_count"] = (
                    positive.rolling(
                        window,
                        min_periods=minimum,
                    ).sum()
                )

                if window in self.trend_windows:

                    group[f"{prefix}_trend"] = (
                        rolling.apply(
                            self.slope,
                            raw=True,
                        )
                    )

            frames.append(group)

        if not frames:

            return result

        return pd.concat(
            frames,
            ignore_index=True,
        )
