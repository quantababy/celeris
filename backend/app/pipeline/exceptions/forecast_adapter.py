
import math

import pandas as pd

from app.pipeline.exceptions.adapter_base import (
    ExceptionAdapter,
    optional_text,
    optional_number,
    optional_date,
    measurement,
    record_reference,
)

from app.pipeline.exceptions.source_registry import (
    ExceptionSourceIntegrityError,
)


FORECAST_ARTIFACT = (
    "forecasts/forecast_p10_p50_p90.parquet"
)

METRICS_ARTIFACT = (
    "forecasts/backtest_metrics.parquet"
)

FORECAST_KEYS = [
    "Origin",
    "Target_Date",
    "SKU_ID",
    "Region",
    "Horizon",
]

FORECAST_COLUMNS = (
    *FORECAST_KEYS,
    "Point_Forecast",
    "P10",
    "P50",
    "P90",
)

METRIC_COLUMNS = (
    "Report_Level",
    "Model",
    "eligible_observations",
    "scored_observations",
    "coverage",
    "wape",
    "bias_pct",
)


def forecast_number(value):

    if value is None or pd.isna(value):
        return None

    try:

        result = float(value)

    except (ValueError, TypeError) as error:

        raise ExceptionSourceIntegrityError(
            "Nonnumeric forecast value"
        ) from error

    return result


class ForecastExceptionAdapter:

    def __init__(
        self,
        registry,
        maximum_rows=100000,
        review_config=None,
    ):

        self.registry = registry

        self.maximum_rows = maximum_rows

        config = review_config or {}

        self.minimum_observations = int(
            config.get(
                "minimum_scored_observations",
                24,
            )
        )

        self.minimum_coverage = float(
            config.get(
                "minimum_evaluation_coverage",
                0.95,
            )
        )

        self.maximum_wape = float(
            config.get(
                "maximum_wape_pct",
                30.0,
            )
        )

        self.maximum_bias = float(
            config.get(
                "maximum_absolute_bias_pct",
                15.0,
            )
        )

        self.evaluation_model = config.get(
            "evaluation_model",
            "selected_policy",
        )

        self.evaluation_level = config.get(
            "evaluation_level",
            "holdout",
        )

        if self.minimum_observations < 1:

            raise ValueError(
                "Invalid minimum observation threshold"
            )

        if not 0 <= self.minimum_coverage <= 1:

            raise ValueError(
                "Invalid evaluation coverage threshold"
            )

        if not all(

            math.isfinite(value) and value >= 0

            for value in (
                self.maximum_wape,
                self.maximum_bias,
            )
        ):

            raise ValueError(
                "Invalid forecast review thresholds"
            )

    def collect_forecasts(
        self,
        root,
        manifest,
    ):

        frame, artifact = self.registry.read(

            source="forecast",

            root=root,

            manifest=manifest,

            name=FORECAST_ARTIFACT,

            required_columns=FORECAST_COLUMNS,

            maximum_rows=self.maximum_rows,
        )

        if frame.empty:

            raise ExceptionSourceIntegrityError(
                "Final forecast artifact is empty"
            )

        if frame[FORECAST_KEYS].isna().any().any():

            raise ExceptionSourceIntegrityError(
                "Missing forecast business keys"
            )

        if frame.duplicated(FORECAST_KEYS).any():

            raise ExceptionSourceIntegrityError(
                "Duplicate final forecast keys"
            )

        if frame["Origin"].nunique() != 1:

            raise ExceptionSourceIntegrityError(
                "Expected a single final forecast origin"
            )

        adapter = ExceptionAdapter(
            self.registry,
            artifact,
        )

        signals = []

        affected_rows = 0

        for row in frame.to_dict(
            orient="records"
        ):

            sku = optional_text(row["SKU_ID"])

            region = optional_text(row["Region"])

            origin = optional_date(row["Origin"])

            target = optional_date(
                row["Target_Date"]
            )

            horizon = optional_number(
                row["Horizon"]
            )

            if (
                not sku
                or not region
                or origin is None
                or target is None
                or horizon is None
            ):

                raise ExceptionSourceIntegrityError(
                    "Invalid final forecast business keys"
                )

            expected_horizon = (

                (target.year - origin.year) * 12

                + target.month

                - origin.month
            )

            if (
                origin.day != 1
                or target.day != 1
                or not 1 <= horizon <= 19
                or horizon != expected_horizon
            ):

                raise ExceptionSourceIntegrityError(
                    "Invalid forecast horizon alignment"
                )

            reference = record_reference(

                sku=sku,

                region=region,

                origin=origin,

                target=target,
            )

            point = forecast_number(
                row["Point_Forecast"]
            )

            quantiles = [

                forecast_number(row[column])

                for column in ("P10", "P50", "P90")
            ]

            values = [point, *quantiles]

            issues = []

            invalid = any(

                value is not None

                and (

                    not math.isfinite(value)

                    or value < 0
                )

                for value in values
            )

            if invalid:

                issues.append((

                    "invalid_forecast_values",

                    "Invalid forecast values",

                    "Negative or nonfinite forecast "
                    "values were detected.",

                    "critical",
                ))

            if any(
                value is None
                for value in values
            ):

                issues.append((

                    "incomplete_forecast",

                    "Incomplete forecast evidence",

                    "One or more point or quantile "
                    "forecasts are unavailable.",

                    "medium",
                ))

            if all(

                value is not None

                and math.isfinite(value)

                and value >= 0

                for value in quantiles
            ):

                p10, p50, p90 = quantiles

                if not p10 <= p50 <= p90:

                    issues.append((

                        "invalid_prediction_interval",

                        "Invalid prediction interval",

                        "Persisted prediction quantiles "
                        "are not monotonically ordered.",

                        "critical",
                    ))

            if issues:

                affected_rows += 1

            for code, title, description, severity in issues:

                signals.append(

                    adapter.build(

                        signal=code,

                        title=title,

                        description=description,

                        recommended_review=(
                            "Inspect final forecast "
                            "validation and model evidence "
                            "before operational use."
                        ),

                        reference=reference,

                        sku=sku,

                        region=region,

                        period_start=target,

                        period_end=target,

                        entity_reference=(
                            f"forecast_origin:{origin}"
                        ),

                        severity=severity,

                        business_evidence_verified=False,
                    )
                )

        return {

            "signals": signals,

            "source_rows": len(frame),

            "emitted_signals": len(signals),

            "skipped_rows":
                len(frame) - affected_rows,

            "run_id": artifact.run_id,

            "artifact": FORECAST_ARTIFACT,

            "provisional": artifact.provisional,
        }

    def collect_metrics(
        self,
        root,
        manifest,
    ):

        frame, artifact = self.registry.read(

            source="forecast",

            root=root,

            manifest=manifest,

            name=METRICS_ARTIFACT,

            required_columns=METRIC_COLUMNS,

            maximum_rows=self.maximum_rows,
        )

        selected = frame.loc[

            frame["Report_Level"].eq(
                self.evaluation_level
            )

            & frame["Model"].eq(
                self.evaluation_model
            )
        ]

        adapter = ExceptionAdapter(
            self.registry,
            artifact,
        )

        signals = []

        affected_rows = 0

        scope_reference = record_reference(

            evaluation_level=self.evaluation_level,

            model=self.evaluation_model,
        )

        # The selected holdout report is a
        # portfolio-level evaluation.

        if len(selected) > 1:

            raise ExceptionSourceIntegrityError(
                "Ambiguous selected evaluation metrics"
            )

        if selected.empty:

            # Missing evaluation must be represented
            # explicitly, not as zero forecast error.

            signals.append(

                adapter.build(

                    signal="incomplete_forecast_evaluation",

                    title="Selected evaluation unavailable",

                    description=(
                        "The expected selected-policy "
                        "holdout evaluation is missing."
                    ),

                    recommended_review=(
                        "Generate compatible backtesting "
                        "evidence before model acceptance."
                    ),

                    reference=scope_reference,

                    entity_reference=scope_reference,

                    severity="medium",
                )
            )

        else:

            row = selected.iloc[0]

            eligible = optional_number(
                row["eligible_observations"]
            )

            scored = optional_number(
                row["scored_observations"]
            )

            coverage = optional_number(
                row["coverage"]
            )

            wape = optional_number(
                row["wape"]
            )

            bias = optional_number(
                row["bias_pct"]
            )

            for count in (eligible, scored):

                if count is not None and (

                    count < 0

                    or not count.is_integer()
                ):

                    raise ExceptionSourceIntegrityError(
                        "Invalid evaluation observation count"
                    )

            if (
                eligible is not None
                and scored is not None
                and scored > eligible
            ):

                raise ExceptionSourceIntegrityError(
                    "Scored observations exceed eligible"
                )

            if (
                coverage is not None
                and not 0 <= coverage <= 1
            ):

                raise ExceptionSourceIntegrityError(
                    "Invalid evaluation coverage"
                )

            if (
                eligible is not None
                and eligible > 0
                and scored is not None
                and coverage is not None
                and not math.isclose(

                    coverage,

                    scored / eligible,

                    rel_tol=1e-8,

                    abs_tol=1e-8,
                )
            ):

                raise ExceptionSourceIntegrityError(
                    "Evaluation coverage is inconsistent"
                )

            if wape is not None and wape < 0:

                raise ExceptionSourceIntegrityError(
                    "Negative WAPE is invalid"
                )

            impacts = (

                measurement(
                    "scored_observations",
                    scored,
                    unit="records",
                ),

                measurement(
                    "evaluation_coverage",
                    coverage,
                    unit="ratio",
                ),

                measurement(
                    "wape",
                    wape,
                    unit="percent",
                ),

                measurement(
                    "forecast_bias",
                    bias,
                    unit="percent",
                ),
            )

            def emit(code, title, description):

                return adapter.build(

                    signal=code,

                    title=title,

                    description=description,

                    recommended_review=(
                        "Inspect selected-policy holdout "
                        "performance and compare against "
                        "validated baseline models."
                    ),

                    reference=scope_reference,

                    entity_reference=scope_reference,

                    severity="medium",

                    impacts=impacts,

                    business_evidence_verified=False,
                )

            insufficient = (

                eligible is None

                or scored is None

                or scored < self.minimum_observations

                or coverage is None

                or coverage < self.minimum_coverage

                or wape is None

                or bias is None
            )

            if insufficient:

                signals.append(emit(

                    "incomplete_forecast_evaluation",

                    "Insufficient evaluation evidence",

                    "Selected-policy evaluation does not "
                    "meet configured observation, "
                    "coverage or metric availability "
                    "requirements.",
                ))

            else:

                if wape > self.maximum_wape:

                    signals.append(emit(

                        "elevated_forecast_error",

                        "Elevated holdout forecast error",

                        f"Measured WAPE {wape:.2f}% "
                        f"exceeds the configured "
                        f"{self.maximum_wape:.2f}% "
                        "review threshold.",
                    ))

                if abs(bias) > self.maximum_bias:

                    signals.append(emit(

                        "excessive_forecast_bias",

                        "Systematic forecast bias",

                        f"Measured signed bias "
                        f"{bias:.2f}% exceeds the "
                        "configured absolute bias "
                        f"threshold of "
                        f"{self.maximum_bias:.2f}%.",
                    ))

            affected_rows = int(bool(signals))

        return {

            "signals": signals,

            "source_rows": len(frame),

            "emitted_signals": len(signals),

            "skipped_rows":
                len(frame) - affected_rows,

            "run_id": artifact.run_id,

            "artifact": METRICS_ARTIFACT,

            "provisional": artifact.provisional,
        }

    def collect(
        self,
        root,
        manifest,
    ):

        reports = [

            self.collect_forecasts(
                root,
                manifest,
            ),

            self.collect_metrics(
                root,
                manifest,
            ),
        ]

        return {

            "signals": [

                signal

                for report in reports

                for signal in report["signals"]
            ],

            "reports": reports,

            "source_rows": sum(

                report["source_rows"]

                for report in reports
            ),

            "emitted_signals": sum(

                report["emitted_signals"]

                for report in reports
            ),

            "skipped_rows": sum(

                report["skipped_rows"]

                for report in reports
            ),

            "run_id": manifest["run_id"],

            "provisional": any(

                report["provisional"]

                for report in reports
            ),
        }
