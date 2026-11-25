
import math

import pandas as pd
import yaml

from app.core.config import settings

from app.pipeline.anomalies.statistical import (
    StatisticalDetector,
    prepare_grid,
)

from app.pipeline.anomalies.seasonal import (
    SeasonalDetector,
)

from app.pipeline.anomalies.changepoints import (
    ChangePointDetector,
)

from app.pipeline.anomalies.taxonomy import (
    AnomalyType,
    Severity,
    Resolution,
    get_definition,
)


KEYS = ["Date", "SKU_ID", "Region"]


class AnomalyScorer:

    def __init__(
        self,
        statistical_weight: float = 0.40,
        seasonal_weight: float = 0.35,
        structural_weight: float = 0.25,

        medium_threshold: float = 0.30,
        high_threshold: float = 0.60,
        critical_threshold: float = 0.85,
    ):

        weights = [
            statistical_weight,
            seasonal_weight,
            structural_weight,
        ]

        if (
            any(w < 0 for w in weights)
            or not math.isclose(sum(weights), 1.0)
        ):

            raise ValueError(
                "Nonnegative weights must sum to 1"
            )

        if not (
            0 <= medium_threshold
            <= high_threshold
            <= critical_threshold
            <= 1
        ):

            raise ValueError(
                "Invalid severity thresholds"
            )

        self.weights = weights

        self.medium = medium_threshold
        self.high = high_threshold
        self.critical = critical_threshold

    def severity(
        self,
        score: float,
    ) -> str:

        if score >= self.critical:
            return Severity.CRITICAL.value

        if score >= self.high:
            return Severity.HIGH.value

        if score >= self.medium:
            return Severity.MEDIUM.value

        return Severity.LOW.value

    @staticmethod
    def number(value) -> float:

        try:

            value = float(value)

        except (TypeError, ValueError):

            return 0.0

        return (
            min(1.0, max(0.0, value))
            if math.isfinite(value)
            else 0.0
        )

    def evaluate(
        self,
        row: pd.Series,
    ) -> dict:

        scores = [
            self.number(
                row.get("stat_score")
            ),
            self.number(
                row.get("seasonal_score")
            ),
            self.number(
                row.get("shift_score")
            ),
        ]

        score = sum(
            weight * evidence
            for weight, evidence
            in zip(self.weights, scores)
        )

        evidence = []

        for flag, code in (
            (
                "stat_detected",
                "stat_anomaly_type",
            ),
            (
                "seasonal_detected",
                "seasonal_anomaly_type",
            ),
            (
                "shift_detected",
                "shift_anomaly_type",
            ),
        ):

            detected = row.get(flag, False)

            anomaly_code = row.get(code)

            if (
                pd.notna(detected)
                and bool(detected)
                and pd.notna(anomaly_code)
            ):

                evidence.append(
                    str(anomaly_code)
                )

        # Do not call unknown observations
        # normal simply because they lack scores.
        if row.get("row_status") == "unknown":

            return {
                "anomaly_detected": True,
                "primary_anomaly": (
                    AnomalyType.UNKNOWN_DEMAND.value
                ),
                "anomaly_category": "unresolved",
                "anomaly_score": None,
                "severity": None,
                "evidence_codes": [
                    AnomalyType.UNKNOWN_DEMAND.value
                ],
                "resolution": Resolution.UNRESOLVED.value,
            }

        if not evidence:

            return {
                "anomaly_detected": False,
                "primary_anomaly": None,
                "anomaly_category": None,
                "anomaly_score": 0.0,
                "severity": None,
                "evidence_codes": [],
                "resolution": "not_flagged",
            }

        # Structural evidence takes precedence
        # as a candidate classification.
        # This does not confirm a new demand regime.
        priority = [
            AnomalyType.UPWARD_SHIFT.value,
            AnomalyType.DOWNWARD_SHIFT.value,
            AnomalyType.UNEXPECTED_ZERO.value,
            AnomalyType.SEASONAL_DEVIATION.value,
            AnomalyType.DEMAND_SPIKE.value,
            AnomalyType.DEMAND_DROP.value,
        ]

        primary = next(
            code
            for code in priority
            if code in evidence
        )

        definition = get_definition(primary)

        return {
            "anomaly_detected": True,
            "primary_anomaly": primary,
            "anomaly_category": definition.category.value,
            "anomaly_score": round(score, 6),
            "severity": self.severity(score),
            "evidence_codes": evidence,
            "resolution": Resolution.REVIEW.value,
        }

    def combine(
        self,
        statistical: pd.DataFrame,
        seasonal: pd.DataFrame,
        structural: pd.DataFrame,
    ) -> pd.DataFrame:

        result = statistical.copy()

        seasonal_columns = [
            column
            for column in seasonal.columns
            if column.startswith("seasonal_")
        ]

        structural_columns = [
            column
            for column in structural.columns
            if column.startswith("shift_")
        ]

        result = result.merge(
            seasonal[
                KEYS + seasonal_columns
            ],
            on=KEYS,
            how="left",
            validate="one_to_one",
        )

        result = result.merge(
            structural[
                KEYS + structural_columns
            ],
            on=KEYS,
            how="left",
            validate="one_to_one",
        )

        rows = [
            self.evaluate(row)
            for _, row in result.iterrows()
        ]

        columns = [
            "anomaly_detected",
            "primary_anomaly",
            "anomaly_category",
            "anomaly_score",
            "severity",
            "evidence_codes",
            "resolution",
        ]

        evidence = pd.DataFrame(
            rows,
            columns=columns,
            index=result.index,
        )

        return pd.concat(
            [result, evidence],
            axis=1,
        )


class AnomalyEngine:

    def __init__(self, config: dict | None = None):

        if config is None:

            path = (
                settings.BASE_DIR
                / "config"
                / "anomalies.yaml"
            )

            with path.open(
                encoding="utf-8"
            ) as file:

                config = yaml.safe_load(file)

        self.statistical = StatisticalDetector(
            **config.get("statistical", {})
        )

        self.seasonal = SeasonalDetector(
            **config.get("seasonal", {})
        )

        self.structural = ChangePointDetector(
            **config.get("changepoints", {})
        )

        self.scorer = AnomalyScorer(
            **config.get("scoring", {})
        )

    def run(
        self,
        dataframe: pd.DataFrame,
    ) -> pd.DataFrame:

        prepared = prepare_grid(
            dataframe
        ).drop(columns="_eligible")

        statistical = (
            self.statistical.detect(prepared)
        )

        seasonal = (
            self.seasonal.detect(prepared)
        )

        structural = (
            self.structural.detect(prepared)
        )

        result = self.scorer.combine(
            statistical,
            seasonal,
            structural,
        )

        return result

    @staticmethod
    def register(
        result: pd.DataFrame,
    ) -> pd.DataFrame:

        return result.loc[
            result["anomaly_detected"]
        ].copy().reset_index(drop=True)
