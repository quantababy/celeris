
from pathlib import Path
from time import perf_counter

import pandas as pd
import yaml

from app.core.config import settings

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
    ForecastHistory,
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

from app.pipeline.forecasting.evaluation import (
    attach_actuals,
    evaluate_models,
)

from app.pipeline.forecasting.segmentation import (
    attach_segments,
)

from app.pipeline.forecasting.selection import (
    ModelSelector,
)

from app.pipeline.forecasting.optimization import (
    optimize_blend,
    predict_blend,
)

from app.pipeline.forecasting.ablation import (
    macro_ablation,
)

from app.pipeline.forecasting.metrics import (
    mase_scale,
)


class RollingBacktester:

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

        self.backtest = config.get(
            "backtesting", {}
        )

        self.availability = (
            availability or {}
        )

        self.delay = publication_delay_months

        self.origins = sorted([
            month_start(value)

            for value in self.backtest.get(
                "origins",
                [],
            )
        ])

        if not self.origins:

            raise ValueError(
                "Backtest origins not configured"
            )

        if len(set(self.origins)) != len(
            self.origins
        ):

            raise ValueError(
                "Duplicate evaluation origins"
            )

        self.holdout = month_start(
            self.backtest.get(
                "holdout_origin",
                self.origins[-1],
            )
        )

        if self.holdout != self.origins[-1]:

            raise ValueError(
                "Holdout must be the final origin"
            )

        self.selection_config = (
            self.backtest.get(
                "selection", {}
            )
        )

        self.boundaries = (
            self.selection_config.get(
                "horizon_boundaries",
                [3, 6, 12, 19],
            )
        )

    def scales(
        self,
        history_store,
        inference,
        origin,
    ):

        pairs = inference[
            ["SKU_ID", "Region"]
        ].drop_duplicates()

        records = []

        period = self.config.get(
            "forecast", {}
        ).get(
            "season_length", 12
        )

        for sku, region in pairs.itertuples(
            index=False,
            name=None,
        ):

            past = history_store.at(
                sku,
                region,
                origin,

                publication_delay_months=(
                    self.delay
                ),
            )

            records.append({
                "SKU_ID": sku,
                "Region": region,

                "MASE_Scale": mase_scale(
                    past,
                    season_length=period,
                ),
            })

        return pd.DataFrame(records)

    def run(
        self,
        loader,
        history,
    ):

        registry = loader.registry()

        history_store = ForecastHistory(
            history,
            availability=self.availability,
        )

        statistical_engine = (
            StatisticalForecastEngine(
                config=self.config,

                availability=self.availability,

                publication_delay_months=(
                    self.delay
                ),
            )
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

        all_scored = []

        historical_candidates = []

        ablations = []

        fold_reports = []

        for origin in self.origins:

            start = perf_counter()

            training = loader.training(
                origin,
                registry=registry,
            )

            inference, labels = loader.fold(
                origin
            )

            inference = prepare_forecast_keys(
                inference
            )

            if not inference[
                "Origin"
            ].eq(origin).all():

                raise ValueError(
                    "Inference origin mismatch"
                )

            ml_engine = MLForecastEngine(
                config=self.config
            ).fit(
                training,
                as_of=origin,
                registry=registry,
            )

            ml_predictions = ml_engine.predict(
                inference
            )

            statistical = (
                statistical_engine.predict(
                    history,
                    inference,
                    allow_fallback=False,
                )
            )

            candidates = pd.concat(
                [
                    statistical,
                    ml_predictions,
                ],
                ignore_index=True,
            )

            ensemble = ForecastEnsemble(
                **ensemble_config
            ).predict(candidates)

            candidates = pd.concat(
                [candidates, ensemble],
                ignore_index=True,
            )

            candidates = attach_segments(
                candidates,
                inference,
                boundaries=self.boundaries,
            )

            # Only previous-fold predictions
            # are supplied to model selection.
            if historical_candidates:

                prior = pd.concat(
                    historical_candidates,
                    ignore_index=True,
                )

            else:

                prior = candidates.iloc[
                    :0
                ].copy()

                prior["Actual"] = pd.Series(
                    dtype=float
                )

                prior["Label_Available_Date"] = (
                    pd.Series(
                        dtype="datetime64[ns]"
                    )
                )

            selector = ModelSelector(
                **self.selection_config
            ).fit(
                prior,
                as_of=origin,
            )

            selected = selector.predict(
                candidates
            )

            selected = attach_segments(
                selected,
                inference,
                boundaries=self.boundaries,
            )

            optimization = optimize_blend(
                prior,
                as_of=origin,

                weight_grid=self.backtest.get(
                    "optimization", {}
                ).get(
                    "weight_grid",
                    [0, 0.25, 0.5, 0.75, 1],
                ),

                minimum_observations=(
                    selector.minimum_observations
                ),

                minimum_origins=(
                    selector.minimum_origins
                ),
            )

            blend = predict_blend(
                candidates,
                optimization["weights"],
            )

            blend = attach_segments(
                blend,
                inference,
                boundaries=self.boundaries,
            )

            # Current evaluation labels have not
            # been used in selection or optimization.
            raw_predictions = pd.concat(
                [
                    candidates,
                    selected,
                    blend,
                ],

                ignore_index=True,
            )

            label_delay = self.backtest.get(
                "label_delay_months",
                self.delay,
            )

            scored = attach_actuals(
                raw_predictions,
                labels,
                label_delay_months=label_delay,
            )

            scales = self.scales(
                history_store,
                inference,
                origin,
            )

            scored = scored.merge(
                scales,
                on=["SKU_ID", "Region"],
                how="left",
                validate="many_to_one",
            )

            scored["Fold_Type"] = (
                "holdout"
                if origin == self.holdout
                else "development"
            )

            # Only original fixed-policy candidates
            # are eligible for future model ranking.
            historical_candidates.append(
                scored.loc[
                    scored["Model"].isin(
                        candidates["Model"].unique()
                    )
                ].copy()
            )

            ablation_report = {
                "status": "disabled"
            }

            if self.backtest.get(
                "ablation", {}
            ).get("enabled", False):

                reduced, ablation_report = (
                    macro_ablation(
                        training,
                        inference,
                        ml_predictions,

                        as_of=origin,

                        config=self.config,

                        registry=registry,
                    )
                )

                if not reduced.empty:

                    comparison = pd.concat(
                        [
                            ml_predictions.loc[
                                ml_predictions[
                                    "Model"
                                ].isin([
                                    "lightgbm_tweedie",
                                    "lightgbm_hurdle",
                                ])
                            ],

                            reduced,
                        ],

                        ignore_index=True,
                    )

                    comparison = attach_actuals(
                        comparison,
                        labels,

                        label_delay_months=(
                            label_delay
                        ),
                    )

                    ablations.append(
                        comparison
                    )

            all_scored.append(
                scored
            )

            fold_reports.append({
                "origin": str(
                    origin.date()
                ),

                "fold_type": (
                    "holdout"

                    if origin == self.holdout

                    else "development"
                ),

                "training_rows": len(training),

                "evaluation_keys": len(inference),

                "prediction_rows": len(scored),

                "known_label_keys": len(
                    scored.loc[
                        scored["Actual"].notna(),
                        FORECAST_KEYS,
                    ].drop_duplicates()
                ),

                "training_summary":
                    ml_engine.summary,

                "blend_optimization":
                    optimization,

                "macro_ablation":
                    ablation_report,

                "duration_seconds": (
                    perf_counter() - start
                ),
            })

            del training
            del ml_engine

        predictions = pd.concat(
            all_scored,
            ignore_index=True,
        )

        validate_predictions(
            predictions
        )

        reports = {

            "portfolio": evaluate_models(
                predictions
            ),

            "by_origin": evaluate_models(
                predictions,
                ["Origin"],
            ),

            "by_horizon": evaluate_models(
                predictions,
                ["Horizon"],
            ),

            "by_demand_class": evaluate_models(
                predictions,
                ["Demand_Class"],
            ),

            "by_family": evaluate_models(
                predictions,
                ["Product_Family"],
            ),

            "by_region": evaluate_models(
                predictions,
                ["Region"],
            ),

            "by_series": evaluate_models(
                predictions,
                ["SKU_ID", "Region"],
            ),

            "holdout": evaluate_models(
                predictions.loc[
                    predictions["Fold_Type"]
                    .eq("holdout")
                ]
            ),
        }

        return {
            "predictions": predictions,

            "metrics": reports,

            "folds": fold_reports,

            "ablation_predictions": (
                pd.concat(
                    ablations,
                    ignore_index=True,
                )

                if ablations

                else pd.DataFrame()
            ),
        }
