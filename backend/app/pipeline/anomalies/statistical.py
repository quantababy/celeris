
import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.pipeline.anomalies.taxonomy import (
    AnomalyType,
)


SERIES_KEYS = ["SKU_ID", "Region"]

REQUIRED_COLUMNS = {
    "Date",
    "SKU_ID",
    "Region",
    "Units_Observed",
    "row_status",
}


def prepare_grid(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:

    missing = REQUIRED_COLUMNS - set(
        dataframe.columns
    )

    if missing:

        raise KeyError(sorted(missing))

    result = dataframe.copy(deep=True)

    result["Date"] = pd.to_datetime(
        result["Date"],
        errors="raise",
    )

    result["Date"] = (
        result["Date"]
        .dt.to_period("M")
        .dt.to_timestamp()
    )

    if result[
        ["Date", *SERIES_KEYS]
    ].isna().any().any():

        raise ValueError(
            "Missing demand-grid keys"
        )

    if result.duplicated(
        ["Date", *SERIES_KEYS]
    ).any():

        raise ValueError(
            "Duplicate monthly demand-grid keys"
        )

    result["Units_Observed"] = (
        pd.to_numeric(
            result["Units_Observed"],
            errors="coerce",
        )
        .astype("Float64")
    )

    values = result[
        "Units_Observed"
    ].to_numpy(
        dtype=float,
        na_value=np.nan,
    )

    eligible = (
        result["row_status"].isin(
            ["observed", "true_zero"]
        ).to_numpy()
        & np.isfinite(values)
        & (values >= 0)
    )

    result["_eligible"] = eligible

    return result.sort_values(
        [*SERIES_KEYS, "Date"]
    ).reset_index(drop=True)


@dataclass(frozen=True)
class StatisticalEvidence:

    baseline: float | None
    mad: float | None
    robust_z: float | None
    lower_bound: float | None
    upper_bound: float | None

    relative_deviation: float | None

    observations: int

    detected: bool

    anomaly_type: str | None

    method: str

    score: float


class StatisticalDetector:

    def __init__(
        self,
        lookback_months: int = 24,
        minimum_observations: int = 8,
        robust_z_threshold: float = 3.5,
        iqr_multiplier: float = 3.0,
        minimum_absolute_deviation: float = 5.0,
        minimum_relative_deviation: float = 0.30,
        zero_mad_relative_threshold: float = 0.50,
    ):

        if lookback_months < minimum_observations:

            raise ValueError(
                "Lookback must cover minimum observations"
            )

        if minimum_observations < 2:

            raise ValueError(
                "Minimum observations must be at least 2"
            )

        if robust_z_threshold <= 0:

            raise ValueError(
                "Robust Z threshold must be positive"
            )

        self.lookback_months = lookback_months
        self.minimum_observations = minimum_observations

        self.z_threshold = robust_z_threshold
        self.iqr_multiplier = iqr_multiplier

        self.min_absolute = (
            minimum_absolute_deviation
        )

        self.min_relative = (
            minimum_relative_deviation
        )

        self.zero_mad_threshold = (
            zero_mad_relative_threshold
        )

    def evaluate(
        self,
        observed: float,
        history,
    ) -> StatisticalEvidence:

        values = np.asarray(
            history,
            dtype=float,
        )

        values = values[
            np.isfinite(values)
            & (values >= 0)
        ]

        n = len(values)

        if (
            n < self.minimum_observations
            or not math.isfinite(observed)
            or observed < 0
        ):

            return StatisticalEvidence(
                baseline=None,
                mad=None,
                robust_z=None,
                lower_bound=None,
                upper_bound=None,
                relative_deviation=None,
                observations=n,
                detected=False,
                anomaly_type=None,
                method="insufficient_history",
                score=0.0,
            )

        median = float(np.median(values))

        mad = float(
            np.median(
                np.abs(values - median)
            )
        )

        q1, q3 = np.quantile(
            values,
            [0.25, 0.75],
        )

        iqr = float(q3 - q1)

        lower = float(
            q1 - self.iqr_multiplier * iqr
        )

        upper = float(
            q3 + self.iqr_multiplier * iqr
        )

        deviation = observed - median

        absolute = abs(deviation)

        relative = (
            absolute / abs(median)
            if median != 0
            else None
        )

        meaningful = (
            absolute >= self.min_absolute
            and (
                relative is None
                or relative >= self.min_relative
            )
        )

        robust_z = (
            0.67448975 * deviation / mad
            if mad > 1e-12
            else None
        )

        z_detected = (
            robust_z is not None
            and abs(robust_z) >= self.z_threshold
        )

        iqr_detected = (
            iqr > 1e-12
            and (
                observed < lower
                or observed > upper
            )
        )

        flat_detected = (
            mad <= 1e-12
            and iqr <= 1e-12
            and (
                relative is None
                or relative >= self.zero_mad_threshold
            )
        )

        methods = []

        if z_detected:
            methods.append("mad")

        if iqr_detected:
            methods.append("iqr")

        if flat_detected:
            methods.append("flat_baseline")

        detected = meaningful and bool(methods)

        anomaly_type = None

        if detected:

            if observed == 0 and median > 0:

                anomaly_type = (
                    AnomalyType.UNEXPECTED_ZERO.value
                )

            elif observed > median:

                anomaly_type = (
                    AnomalyType.DEMAND_SPIKE.value
                )

            else:

                anomaly_type = (
                    AnomalyType.DEMAND_DROP.value
                )

        score = 0.0

        if detected:

            magnitude = (
                abs(robust_z) / self.z_threshold
                if robust_z is not None
                else (
                    relative / self.min_relative
                    if relative is not None
                    and self.min_relative > 0
                    else absolute / max(
                        self.min_absolute, 1e-12
                    )
                )
            )

            score = min(
                1.0,
                max(0.5, magnitude / 3.0),
            )

        return StatisticalEvidence(
            baseline=median,
            mad=mad,
            robust_z=robust_z,
            lower_bound=lower,
            upper_bound=upper,
            relative_deviation=relative,
            observations=n,
            detected=detected,
            anomaly_type=anomaly_type,
            method=(
                "|".join(methods)
                if detected
                else "normal"
            ),
            score=score,
        )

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

            dates = group["Date"].tolist()

            units = group[
                "Units_Observed"
            ].to_numpy(
                dtype=float,
                na_value=np.nan,
            )

            eligible = group[
                "_eligible"
            ].to_numpy()

            left = 0

            for i, date in enumerate(dates):

                cutoff = (
                    date - pd.DateOffset(
                        months=self.lookback_months
                    )
                )

                while (
                    left < i
                    and dates[left] < cutoff
                ):

                    left += 1

                history = units[left:i][
                    eligible[left:i]
                ]

                observed = (
                    float(units[i])
                    if eligible[i]
                    else float("nan")
                )

                item = self.evaluate(
                    observed,
                    history,
                )

                evidence.append(item.__dict__)

        columns = list(
            StatisticalEvidence
            .__dataclass_fields__
        )

        frame = pd.DataFrame(
            evidence,
            columns=columns,
            index=result.index,
        ).add_prefix("stat_")

        return pd.concat(
            [
                result.drop(columns="_eligible"),
                frame,
            ],
            axis=1,
        )
