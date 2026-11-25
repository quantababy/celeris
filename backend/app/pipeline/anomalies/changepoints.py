
import numpy as np
import pandas as pd

from app.pipeline.anomalies.statistical import (
    prepare_grid,
    SERIES_KEYS,
)

from app.pipeline.anomalies.taxonomy import (
    AnomalyType,
)


class ChangePointDetector:

    def __init__(
        self,
        reference_window: int = 12,
        recent_window: int = 3,
        minimum_reference_observations: int = 9,
        minimum_recent_observations: int = 3,
        minimum_relative_shift: float = 0.30,
        minimum_absolute_shift: float = 5.0,
        minimum_directional_support: float = 1.0,
    ):

        if not (
            1 <= minimum_reference_observations
            <= reference_window
        ):

            raise ValueError(
                "Invalid reference window"
            )

        if not (
            1 <= minimum_recent_observations
            <= recent_window
        ):

            raise ValueError(
                "Invalid recent window"
            )

        if minimum_relative_shift <= 0:

            raise ValueError(
                "Relative shift must be positive"
            )

        if not (
            0 < minimum_directional_support <= 1
        ):

            raise ValueError(
                "Invalid directional support"
            )

        self.reference_window = reference_window
        self.recent_window = recent_window

        self.minimum_reference = (
            minimum_reference_observations
        )

        self.minimum_recent = (
            minimum_recent_observations
        )

        self.relative_threshold = (
            minimum_relative_shift
        )

        self.absolute_threshold = (
            minimum_absolute_shift
        )

        self.minimum_support = (
            minimum_directional_support
        )

    @staticmethod
    def valid(values):

        values = np.asarray(
            values,
            dtype=float,
        )

        return values[
            np.isfinite(values)
            & (values >= 0)
        ]

    def evaluate(
        self,
        reference,
        recent,
    ) -> dict:

        reference = self.valid(reference)
        recent = self.valid(recent)

        result = {
            "shift_reference": None,
            "shift_recent": None,
            "shift_relative": None,
            "shift_directional_support": 0.0,

            "shift_reference_observations": len(reference),
            "shift_recent_observations": len(recent),

            "shift_detected": False,
            "shift_anomaly_type": None,
            "shift_score": 0.0,
        }

        if (
            len(reference) < self.minimum_reference
            or len(recent) < self.minimum_recent
        ):

            return result

        baseline = float(
            np.median(reference)
        )

        current = float(
            np.median(recent)
        )

        difference = current - baseline

        relative = (
            difference / baseline
            if baseline > 0
            else None
        )

        minimum_change = max(
            self.absolute_threshold,
            baseline * self.relative_threshold,
        )

        if difference > 0:

            support = float(
                np.mean(
                    recent >= baseline + minimum_change
                )
            )

        elif difference < 0:

            support = float(
                np.mean(
                    recent <= baseline - minimum_change
                )
            )

        else:

            support = 0.0

        detected = (
            abs(difference) >= minimum_change
            and support >= self.minimum_support
        )

        anomaly_type = None
        score = 0.0

        if detected:

            anomaly_type = (
                AnomalyType.UPWARD_SHIFT.value
                if difference > 0
                else AnomalyType.DOWNWARD_SHIFT.value
            )

            magnitude = (
                abs(difference)
                / max(minimum_change, 1e-12)
            )

            score = min(
                1.0,
                max(0.5, magnitude / 3.0),
            ) * support

        result.update({
            "shift_reference": baseline,
            "shift_recent": current,
            "shift_relative": relative,
            "shift_directional_support": support,
            "shift_detected": detected,
            "shift_anomaly_type": anomaly_type,
            "shift_score": score,
        })

        return result

    def detect(
        self,
        dataframe: pd.DataFrame,
    ) -> pd.DataFrame:

        result = prepare_grid(dataframe)

        evidence = []

        for _, group in result.groupby(
            SERIES_KEYS,
            sort=False,
        ):

            # Unknown calendar months must not be
            # treated as consecutive observations.
            indexed = group.set_index("Date")

            series = indexed[
                "Units_Observed"
            ].where(
                indexed["_eligible"]
            )

            calendar = pd.date_range(
                indexed.index.min(),
                indexed.index.max(),
                freq="MS",
            )

            dense = series.reindex(calendar)

            values = dense.to_numpy(
                dtype=float,
                na_value=np.nan,
            )

            positions = {
                date: i
                for i, date in enumerate(calendar)
            }

            for _, row in group.iterrows():

                position = positions[
                    row["Date"]
                ]

                recent_start = max(
                    0,
                    position - self.recent_window + 1,
                )

                reference_start = max(
                    0,
                    recent_start - self.reference_window,
                )

                reference = values[
                    reference_start:recent_start
                ]

                recent = values[
                    recent_start:position + 1
                ]

                if not row["_eligible"]:

                    recent = np.array([])

                item = self.evaluate(
                    reference,
                    recent,
                )

                evidence.append(item)

        columns = list(
            self.evaluate([], []).keys()
        )

        frame = pd.DataFrame(
            evidence,
            columns=columns,
            index=result.index,
        )

        return pd.concat(
            [
                result.drop(columns="_eligible"),
                frame,
            ],
            axis=1,
        )
