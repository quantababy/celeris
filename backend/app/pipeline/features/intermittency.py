
import numpy as np
import pandas as pd

from app.pipeline.features.contracts import (
    SERIES_KEYS,
)


class IntermittencyFeatures:

    def __init__(
        self,
        lookback_months: int = 24,
        minimum_observations: int = 12,
        minimum_positive_observations: int = 2,
        minimum_coverage: float = 0.80,
        adi_threshold: float = 1.32,
        cv2_threshold: float = 0.49,
        publication_delay_months: int = 0,
    ):

        if not (
            1 <= minimum_observations
            <= lookback_months
        ):

            raise ValueError(
                "Invalid observation requirements"
            )

        if not (
            2 <= minimum_positive_observations
            <= lookback_months
        ):

            raise ValueError(
                "Invalid positive observation requirement"
            )

        if not 0 < minimum_coverage <= 1:

            raise ValueError(
                "Invalid coverage threshold"
            )

        if (
            adi_threshold <= 0
            or cv2_threshold < 0
            or publication_delay_months < 0
        ):

            raise ValueError(
                "Invalid intermittency configuration"
            )

        self.lookback = lookback_months

        self.minimum_observations = (
            minimum_observations
        )

        self.minimum_positive = (
            minimum_positive_observations
        )

        self.minimum_coverage = (
            minimum_coverage
        )

        self.adi_threshold = adi_threshold

        self.cv2_threshold = cv2_threshold

        self.delay = publication_delay_months

    def evaluate(
        self,
        values,
    ) -> dict:

        values = np.asarray(
            values,
            dtype=float,
        )

        valid_mask = (
            np.isfinite(values)
            & (values >= 0)
        )

        valid = values[valid_mask]

        positive = valid[
            valid > 0
        ]

        n = len(valid)
        n_positive = len(positive)

        coverage = n / self.lookback

        result = {
            "intermittency_adi": None,
            "intermittency_cv2": None,
            "intermittency_zero_rate": None,
            "intermittency_positive_mean": None,

            "intermittency_observations": n,

            "intermittency_positive_count": (
                n_positive
            ),

            "intermittency_coverage": coverage,

            "demand_class": "insufficient_history",
        }

        if n:

            result[
                "intermittency_zero_rate"
            ] = float(
                np.mean(valid == 0)
            )

        if (
            n < self.minimum_observations
            or coverage < self.minimum_coverage
        ):

            return result

        if n_positive == 0:

            result["demand_class"] = (
                "all_zero"
            )

            return result

        mean = float(
            positive.mean()
        )

        adi = n / n_positive

        result.update({
            "intermittency_adi": float(adi),

            "intermittency_positive_mean": mean,
        })

        if n_positive < self.minimum_positive:

            result["demand_class"] = (
                "sparse_insufficient"
            )

            return result

        cv2 = float(
            (positive.std(ddof=0) / mean) ** 2
        )

        if adi < self.adi_threshold:

            demand_class = (
                "smooth"
                if cv2 < self.cv2_threshold
                else "erratic"
            )

        else:

            demand_class = (
                "intermittent"
                if cv2 < self.cv2_threshold
                else "lumpy"
            )

        result.update({
            "intermittency_cv2": cv2,
            "demand_class": demand_class,
        })

        return result

    def transform(
        self,
        dataframe: pd.DataFrame,
    ) -> pd.DataFrame:

        result = dataframe.copy(deep=True)

        result = result.sort_values(
            [*SERIES_KEYS, "Date"]
        ).reset_index(drop=True)

        evidence = []

        for _, group in result.groupby(
            SERIES_KEYS,
            sort=False,
        ):

            values = (
                group["history_demand"]
                .astype(float)
                .shift(self.delay)
                .to_numpy()
            )

            for i in range(len(values)):

                start = max(
                    0,
                    i - self.lookback + 1,
                )

                evidence.append(
                    self.evaluate(
                        values[start:i + 1]
                    )
                )

        columns = list(
            self.evaluate([]).keys()
        )

        frame = pd.DataFrame(
            evidence,
            columns=columns,
            index=result.index,
        )

        return pd.concat(
            [result, frame],
            axis=1,
        )
