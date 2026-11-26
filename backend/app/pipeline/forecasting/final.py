
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from app.core.config import settings

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    month_start,
    prepare_forecast_keys,
    validate_predictions,
)

from app.pipeline.forecasting.statistical import (
    StatisticalForecastEngine,
)

from app.pipeline.forecasting.training import (
    MLForecastEngine,
)

from app.pipeline.forecasting.ensemble import (
    ForecastEnsemble,
)

from app.pipeline.forecasting.selection import (
    ModelSelector,
)

from app.pipeline.forecasting.segmentation import (
    attach_segments,
)

from app.pipeline.forecasting.probabilistic import (
    ProbabilisticForecastEngine,
)

from app.pipeline.forecasting.validation import (
    validate_probabilistic,
)

from app.pipeline.forecasting.constraints import (
    LifecycleConstraints,
)

from app.pipeline.forecasting.overlays import (
    EventOverlayEngine,
)

from app.pipeline.reconciliation.bottom_up import (
    BottomUpReconciler,
)

from app.pipeline.reconciliation.validation import (
    validate_aggregate_report,
)


class FinalForecastEngine:

    def __init__(
        self,
        config=None,
        config_path=None,
        availability=None,
        publication_delay_months=0,
    ):

        if config is None:

            path = Path(
                config_path

                or settings.BASE_DIR
                / "config"
                / "forecasting.yaml"
            )

            config = yaml.safe_load(
                path.read_text(
                    encoding="utf-8"
                )
            )

        self.config = config

        self.final = config.get(
            "final_forecasting", {}
        )

        self.origin = month_start(
            self.final.get(
                "origin",
                "2026-10-01",
            )
        )

        self.start = month_start(
            self.final.get(
                "start",
                "2026-11-01",
            )
        )

        self.end = month_start(
            self.final.get(
                "end",
                "2028-05-01",
            )
        )

        if (
            self.start != self.origin
            + pd.DateOffset(months=1)

            or self.end != self.origin
            + pd.DateOffset(months=19)
        ):

            raise ValueError(
                "Invalid final forecast window"
            )

        self.availability = (
            availability or {}
        )

        self.delay = publication_delay_months

        self.lifecycle = LifecycleConstraints(
            **self.final.get(
                "lifecycle", {}
            )
        )

        self.events = EventOverlayEngine(
            **self.final.get(
                "events", {}
            )
        )

        self.ml_engine = None

        self.probability_engine = None

    def validate_inference(
        self,
        inference,
    ):

        frame = prepare_forecast_keys(
            inference
        )

        if frame.empty:

            raise ValueError(
                "Empty final inference dataset"
            )

        if not frame["Origin"].eq(
            self.origin
        ).all():

            raise ValueError(
                "Final origin mismatch"
            )

        if not frame[
            "Target_Date"
        ].between(
            self.start,
            self.end,
        ).all():

            raise ValueError(
                "Forecast outside final window"
            )

        return frame

    def emergency_fallback(
        self,
        selected,
        candidates,
    ):

        config = self.final.get(
            "point_forecast", {}
        )

        if not config.get(
            "allow_emergency_fallback",
            True,
        ):

            return selected

        model = config.get(
            "emergency_model",
            "lightgbm_tweedie",
        )

        alternative = candidates.loc[
            candidates["Model"].eq(model),

            FORECAST_KEYS + ["Prediction"],
        ].rename(
            columns={
                "Prediction":
                    "_emergency_prediction"
            }
        )

        result = selected.merge(
            alternative,

            on=FORECAST_KEYS,

            how="left",

            validate="one_to_one",
        )

        missing = (

            result["Prediction"].isna()

            & result[
                "_emergency_prediction"
            ].notna()
        )

        result.loc[
            missing,
            "Prediction",
        ] = result.loc[
            missing,
            "_emergency_prediction",
        ]

        result.loc[
            missing,
            "Selected_Model",
        ] = model

        result.loc[
            missing,
            "Selection_Level",
        ] = "emergency_fallback"

        result.loc[
            missing,
            "Method",
        ] = f"emergency_{model}"

        return result.drop(
            columns="_emergency_prediction"
        )

    def uncertainty(
        self,
        inference,
        selected,
        evidence,
    ):

        engine = self.probability_engine

        primary = engine.predict(
            inference,

            selected,

            historical_predictions=evidence,

            method="empirical_residual",
        )

        fallback = engine.predict(
            inference,

            selected,

            method="quantile_ml",
        )

        # Explicit key-based alignment.
        columns = [
            "P10",
            "P50",
            "P90",
            "Quantile_Crossing",
        ]

        alternatives = fallback[
            FORECAST_KEYS + columns
        ].rename(
            columns={
                column: f"_fallback_{column}"

                for column in columns
            }
        )

        result = primary.merge(
            alternatives,

            on=FORECAST_KEYS,

            how="left",

            validate="one_to_one",
        )

        missing = result[
            "P50"
        ].isna()

        available = result[
            "_fallback_P50"
        ].notna()

        use_fallback = (
            missing & available
        )

        for column in columns:

            result.loc[
                use_fallback,
                column,
            ] = result.loc[
                use_fallback,

                f"_fallback_{column}",
            ]

        result.loc[
            use_fallback,
            "Quantile_Method",
        ] = "quantile_ml_fallback"

        result[
            "Uncertainty_Evidence_Status"
        ] = np.select(

            [
                result["P50"].isna(),

                result["Quantile_Method"].eq(
                    "empirical_residual"
                ),
            ],

            [
                "unavailable",
                "historical_residual_evidence",
            ],

            default="unverified_ml_fallback",
        )

        return result.drop(
            columns=[
                f"_fallback_{column}"

                for column in columns
            ]
        )

    def run(
        self,
        training,
        inference,
        history,
        historical_predictions,
        registry=None,
        lifecycle_master=None,
        overlays=None,
    ):

        features = self.validate_inference(
            inference
        )

        validate_predictions(
            historical_predictions
        )

        if "Actual" not in historical_predictions:

            raise KeyError("Actual")

        if (
            "Label_Available_Date"
            not in historical_predictions
        ):

            raise KeyError(
                "Label_Available_Date"
            )

        if "Product_Family" not in features:

            raise KeyError(
                "Product_Family"
            )

        # Final independent ML model.
        self.ml_engine = MLForecastEngine(
            config=self.config
        ).fit(

            training,

            as_of=self.origin,

            registry=registry,
        )

        ml = self.ml_engine.predict(
            features
        )

        statistical = (
            StatisticalForecastEngine(
                config=self.config,

                availability=self.availability,

                publication_delay_months=(
                    self.delay
                ),
            ).predict(

                history,

                features,

                allow_fallback=False,
            )
        )

        candidates = pd.concat(
            [statistical, ml],

            ignore_index=True,
        )

        ensemble_config = self.config.get(
            "machine_learning", {}
        ).get(
            "ensemble",
            {
                "weights": {
                    "seasonal_naive": 1,

                    "lightgbm_tweedie": 1,

                    "lightgbm_hurdle": 1,
                },

                "minimum_available_models": 2,
            },
        )

        ensemble = ForecastEnsemble(
            **ensemble_config
        ).predict(
            candidates
        )

        candidates = pd.concat(
            [candidates, ensemble],

            ignore_index=True,
        )

        selection_config = self.config.get(
            "backtesting", {}
        ).get(
            "selection", {}
        )

        boundaries = selection_config.get(
            "horizon_boundaries",
            [3, 6, 12, 19],
        )

        candidates = attach_segments(
            candidates,
            features,

            boundaries=boundaries,
        )

        # Only original forecasting candidates
        # enter final model selection.

        evidence = historical_predictions.loc[
            historical_predictions["Model"].isin(
                candidates["Model"].unique()
            )
        ].copy()

        selector = ModelSelector(
            **selection_config
        ).fit(

            evidence,

            as_of=self.origin,
        )

        selected = selector.predict(
            candidates
        )

        selected = self.emergency_fallback(
            selected,
            candidates,
        )

        validate_predictions(selected)

        # Independently trained quantile models.
        self.probability_engine = (
            ProbabilisticForecastEngine(
                config=self.config
            ).fit(

                training,

                as_of=self.origin,

                registry=registry,
            )
        )

        forecasts = self.uncertainty(
            features,
            selected,
            historical_predictions,
        )

        metadata = attach_segments(
            selected,
            features,

            boundaries=boundaries,
        )

        forecasts = forecasts.merge(

            metadata[
                [
                    *FORECAST_KEYS,

                    "Selected_Model",

                    "Selection_Level",

                    "Selection_Metric",

                    "Selection_Score",

                    "Selection_Observations",

                    "Selection_Origins",

                    "Product_Family",

                    "Demand_Class",

                    "Horizon_Band",
                ]
            ],

            on=FORECAST_KEYS,

            how="left",

            validate="one_to_one",
        )

        forecasts = self.lifecycle.apply(
            forecasts,

            master=lifecycle_master,
        )

        forecasts = self.events.apply(
            forecasts,

            overlays=overlays,
        )

        fixed = forecasts[
            "Lifecycle_Fixed_Zero"
        ]

        forecasts.loc[
            fixed,
            "Uncertainty_Evidence_Status",
        ] = "verified_structural_zero"

        adjusted = forecasts[
            "Event_Multiplier"
        ].ne(1.0)

        forecasts.loc[
            adjusted,
            "Uncertainty_Evidence_Status",
        ] = "event_adjustment_requires_validation"

        validate_probabilistic(
            forecasts
        )

        aggregates = BottomUpReconciler().aggregate(
            forecasts
        )

        validate_aggregate_report(
            forecasts,
            aggregates,
        )

        missing_points = int(
            forecasts["Point_Forecast"]
            .isna().sum()
        )

        missing_intervals = int(
            forecasts["P50"]
            .isna().sum()
        )

        unverified = int(
            forecasts[
                "Uncertainty_Evidence_Status"
            ].isin([
                "unverified_ml_fallback",

                "unavailable",

                "event_adjustment_requires_validation",
            ]).sum()
        )

        if len(forecasts) != len(features):

            raise AssertionError(
                "Final forecast row accounting mismatch"
            )

        return {
            "forecasts": forecasts,

            "aggregates": aggregates,

            "candidates": candidates,

            "selected": selected,

            "summary": {

                "forecast_rows":
                    len(forecasts),

                "aggregate_rows":
                    len(aggregates),

                "candidate_rows":
                    len(candidates),

                "candidate_count": int(
                    candidates["Model"].nunique()
                ),

                "missing_point_forecasts":
                    missing_points,

                "missing_intervals":
                    missing_intervals,

                "unverified_intervals":
                    unverified,

                "structural_zero_forecasts":
                    int(fixed.sum()),

                "event_adjusted_forecasts":
                    int(adjusted.sum()),

                "selected_models": (
                    forecasts["Selected_Model"]
                    .value_counts(dropna=False)
                    .to_dict()
                ),

                "quantile_methods": (
                    forecasts["Quantile_Method"]
                    .value_counts()
                    .to_dict()
                ),

                "ml_training":
                    self.ml_engine.summary,

                "probabilistic_training":
                    self.probability_engine.summary,

                # Artifact and production release
                # validation follows in Step 21B.

                "production_ready": False,
            },
        }
