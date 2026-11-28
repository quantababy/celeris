
import argparse
import json

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd
import yaml

from app.core.config import settings

from app.pipeline.cleaning.artifacts import (
    read_latest_manifest,
)

from app.pipeline.anomalies.artifacts import (
    read_anomaly_manifest,
)

from app.pipeline.features.artifacts import (
    read_feature_manifest,
)

from app.pipeline.anomalies.contracts import (
    safe_path,
    verify_fingerprint,
    read_verified_artifact,
)

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.ingestion.reader import (
    CSVReader,
)

from app.pipeline.features.builder import (
    AdvancedFeatureBuilder,
)

from app.pipeline.forecasting.artifacts import (
    ForecastArtifactStore,
    read_backtest_manifest,
    json_safe,
)

from app.pipeline.forecasting.dataset_loader import (
    BacktestDatasetLoader,
)

from app.pipeline.forecasting.final import (
    FinalForecastEngine,
)

from app.pipeline.forecasting.submission import (
    SubmissionBuilder,
)

from app.pipeline.forecasting.release import (
    evaluate_release,
)

from app.pipeline.simulation.model_registry import (
    FrozenModelRegistry,
)

from app.pipeline.simulation.frozen_portfolio import (
    FrozenPortfolio,
)

USABLE_STATUSES = {
    "completed",
    "completed_provisional",
}


def verify_lineage(
    cleaning,
    anomalies,
    features,
    backtests,
):

    for name, manifest in [
        ("WS1", cleaning),
        ("WS2", anomalies),
        ("WS3", features),
        ("WS4_BACKTEST", backtests),
    ]:

        if (
            not manifest

            or manifest.get("status")
            not in USABLE_STATUSES
        ):

            raise ValueError(
                f"Usable {name} manifest required"
            )

    relationships = [

        (
            anomalies.get("upstream_run_id"),
            cleaning["run_id"],
        ),

        (
            features.get("upstream_run_id"),
            anomalies["run_id"],
        ),

        (
            features.get("cleaning_run_id"),
            cleaning["run_id"],
        ),

        (
            backtests.get("upstream_run_id"),
            features["run_id"],
        ),
    ]

    if any(
        actual != expected

        for actual, expected
        in relationships
    ):

        raise ValueError(
            "Upstream artifact lineage mismatch"
        )

    return True


def final_inference_name(manifest):

    candidates = [

        name

        for name in manifest.get(
            "artifacts", {}
        )

        if name.startswith("features/")

        and name.endswith(".parquet")

        and "inference" in name.lower()

        and "backtest" not in name.lower()
    ]

    if len(candidates) != 1:

        raise ValueError(
            "Expected exactly one final inference "
            f"artifact; found {candidates}"
        )

    return candidates[0]


class ForecastRunner:

    def __init__(
        self,
        output_dir=None,
        raw_dir=None,
        config_path=None,
        features_path=None,
    ):

        self.root = Path(
            output_dir
            or settings.OUTPUT_DIR
        )

        self.raw_dir = Path(
            raw_dir
            or settings.RAW_DIR
        )

        self.config_path = Path(
            config_path

            or settings.BASE_DIR
            / "config"
            / "forecasting.yaml"
        )

        self.features_path = Path(
            features_path

            or settings.BASE_DIR
            / "config"
            / "features.yaml"
        )

    def verify_sources(self, cleaning):

        for metadata in cleaning.get(
            "source_fingerprints", {}
        ).values():

            verify_fingerprint(
                safe_path(
                    self.raw_dir,
                    metadata["filename"],
                ),

                metadata,
            )

    def test_keys(self, cleaning):

        metadata = cleaning[
            "source_fingerprints"
        ].get("test")

        if metadata is None:

            raise ValueError(
                "Verified test source unavailable"
            )

        path = safe_path(
            self.raw_dir,
            metadata["filename"],
        )

        verify_fingerprint(
            path,
            metadata,
        )

        frame = CSVReader().read(
            path
        ).dataframe

        verify_fingerprint(
            path,
            metadata,
        )

        return frame[
            ["Date", "SKU_ID", "Region"]
        ].copy()

    def run(
        self,
        allow_provisional=False,
    ):

        started = datetime.now(
            timezone.utc
        )

        run_id = uuid4().hex

        store = ForecastArtifactStore(
            self.root,
            run_id,
        )

        manifest = {
            "run_id": run_id,

            "stage": "WS4_FINAL",

            "status": "running",

            "started_at":
                started.isoformat(),

            "ready_for_production": False,

            "upstream_runs": {},

            "summary": {},

            "blockers": [],
        }

        try:

            forecast_hash = fingerprint_file(
                self.config_path
            )

            feature_hash = fingerprint_file(
                self.features_path
            )

            config = yaml.safe_load(
                self.config_path.read_text(
                    encoding="utf-8"
                )
            )

            feature_config = yaml.safe_load(
                self.features_path.read_text(
                    encoding="utf-8"
                )
            )

            manifest[
                "configuration_fingerprints"
            ] = {
                "forecasting": forecast_hash,
                "features": feature_hash,
            }

            cleaning = read_latest_manifest(
                self.root
            )

            anomalies = read_anomaly_manifest(
                self.root
            )

            features = read_feature_manifest(
                self.root
            )

            backtests = read_backtest_manifest(
                self.root
            )

            try:

                verify_lineage(
                    cleaning,
                    anomalies,
                    features,
                    backtests,
                )

            except ValueError as error:

                manifest["status"] = (
                    "awaiting_upstream"
                )

                manifest["blockers"].append(
                    str(error)
                )

            else:

                manifest["upstream_runs"] = {

                    "cleaning":
                        cleaning["run_id"],

                    "anomalies":
                        anomalies["run_id"],

                    "features":
                        features["run_id"],

                    "backtesting":
                        backtests["run_id"],
                }

                ready = all([

                    cleaning.get(
                        "ready_for_forecasting",
                        False,
                    ),

                    anomalies.get(
                        "ready_for_features",
                        False,
                    ),

                    features.get(
                        "ready_for_training",
                        False,
                    ),

                    backtests.get(
                        "ready_for_production",
                        False,
                    ),
                ])

                if not (
                    ready or allow_provisional
                ):

                    manifest["status"] = (
                        "awaiting_upstream"
                    )

                    manifest["blockers"].append(
                        "Upstream production gates closed"
                    )

                else:

                    self.execute(
                        store,
                        manifest,
                        config,
                        feature_config,
                        cleaning,
                        anomalies,
                        features,
                        backtests,
                        forecast_hash,
                        feature_hash,
                        allow_provisional,
                    )

        except Exception as error:

            manifest["status"] = "failed"

            manifest["blockers"].append(
                f"{type(error).__name__}: {error}"
            )

        finished = datetime.now(
            timezone.utc
        )

        manifest["finished_at"] = (
            finished.isoformat()
        )

        manifest["duration_seconds"] = round(
            (finished - started).total_seconds(),
            4,
        )

        return store.publish(manifest)

    def execute(
        self,
        store,
        manifest,
        config,
        feature_config,
        cleaning,
        anomalies,
        features,
        backtests,
        forecast_hash,
        feature_hash,
        allow_provisional,
    ):

        self.verify_sources(cleaning)

        verify_fingerprint(
            self.config_path,

            backtests[
                "configuration_fingerprints"
            ]["forecasting"],
        )

        verify_fingerprint(
            self.features_path,

            features[
                "configuration_fingerprints"
            ]["features"],
        )

        verify_fingerprint(
            self.features_path,

            backtests[
                "configuration_fingerprints"
            ]["features"],
        )

        loader_config = {
            **config.get(
                "backtesting", {}
            ),

            "allow_provisional_experiments":
                allow_provisional,
        }

        # Final training uses more historical origins than
        # individual backtest folds. Keep a bounded runtime budget
        # without changing the backtested model configuration.
        loader_config["memory"] = {
            **loader_config.get("memory", {}),
            "maximum_materialized_bytes": 4 * 1024**3,
            "duckdb_memory_limit": "3GB",
        }

        manifest["runtime_memory_budget"] = (
            loader_config["memory"].copy()
        )

        loader = BacktestDatasetLoader(
            self.root,
            config=loader_config,
        )

        if loader.manifest["run_id"] != (
            features["run_id"]
        ):

            raise ValueError(
                "Feature run changed during initialization"
            )

        registry = loader.registry()

        inference = read_verified_artifact(
            self.root,

            features,

            final_inference_name(features),
        )

        history = read_verified_artifact(
            self.root,

            anomalies,

            "clean/demand_unconstrained.parquet",
        )

        evidence = read_verified_artifact(
            self.root,

            backtests,

            "forecasts/backtest_predictions.parquet",
        )

        keys = self.test_keys(cleaning)

        feature_builder = AdvancedFeatureBuilder(
            config=feature_config
        )

        engine = FinalForecastEngine(

            config=config,

            availability=(
                feature_builder.availability
            ),

            publication_delay_months=(
                feature_builder.delay
            ),
        )

        final_config = config.get(
            "final_forecasting", {}
        )

        # Do not fabricate source adapters for
        # unconfirmed lifecycle or overlay data.
        if final_config.get(
            "lifecycle", {}
        ).get(
            "contracts_confirmed", False
        ):

            raise ValueError(
                "Verified lifecycle availability "
                "adapter required"
            )

        if final_config.get(
            "events", {}
        ).get(
            "allow_reviewed_overlays", False
        ):

            raise ValueError(
                "Verified event overlay adapter required"
            )

        training = loader.training(
            engine.origin,
            registry=registry,
        )

        output = engine.run(

            training=training,

            inference=inference,

            history=history,

            historical_predictions=evidence,

            registry=registry,
        )

        forecasts = output["forecasts"]

        summary = output["summary"]


        model_registry = (
            FrozenModelRegistry.persist(

                store=store,

                engine=engine.ml_engine,

                forecast_run_id=manifest["run_id"],
            )
        )

        frozen_features = (
            engine.validate_inference(
                inference
            )
        )

        store.write_frame(

            "features/frozen_inference.parquet",

            frozen_features,
        )

        # The manifest is not yet published.
        # Construct a temporary artifact inventory
        # for secure model restoration.

        provisional_manifest = {
            **manifest,

            "artifacts":
                store.artifacts.copy(),
        }

        restored, _ = (
            FrozenModelRegistry.restore(

                self.root,

                provisional_manifest,
            )
        )

        mutable_features = {

            column

            for column in frozen_features.columns

            if column.startswith("macro_")

            and column.endswith((
                "_target_value",
                "_target_available",
                "_target_uses_projection",
            ))
        }

        portfolio = FrozenPortfolio(

            restored,

            mutable_features=(
                mutable_features
            ),
        )

        parity = portfolio.run(

            baseline_features=frozen_features,

            scenario_features=frozen_features.copy(),

            reference_candidates=output["candidates"],

            final_forecasts=forecasts,
        )

        parity_report = {
            "model_run_id":
                model_registry["model_run_id"],

            "forecast_run_id":
                manifest["run_id"],

            "ml_parity":
                parity["ml_parity"],

            "ensemble_parity":
                parity["ensemble_parity"],

            "zero_shock_final_parity":
                True,

            "mutable_macro_features":
                sorted(mutable_features),

            "production_ready":
                False,
        }

        store.write_json(

            "reports/model_parity.json",

            json_safe(parity_report),
        )

        summary["frozen_model_registry"] = (
            model_registry
        )

        summary["frozen_model_parity"] = (
            parity_report
        )

        builder = SubmissionBuilder(
            **final_config.get(
                "submission", {}
            )
        )

        submission = builder.build(
            keys,
            forecasts,
        )

        submission_validation = builder.validate(
            submission,
            keys,
        )

        # Repeat integrity checks after model fitting.
        self.verify_sources(cleaning)

        verify_fingerprint(
            self.config_path,
            forecast_hash,
        )

        verify_fingerprint(
            self.features_path,
            feature_hash,
        )

        current = [
            read_latest_manifest(self.root),
            read_anomaly_manifest(self.root),
            read_feature_manifest(self.root),
            read_backtest_manifest(self.root),
        ]

        pinned = [
            cleaning,
            anomalies,
            features,
            backtests,
        ]

        if any(

            latest is None

            or latest["run_id"] != previous["run_id"]

            for latest, previous
            in zip(current, pinned)
        ):

            raise ValueError(
                "Upstream manifests changed during forecasting"
            )

        release = evaluate_release(

            config=final_config.get(
                "release", {}
            ),

            summary=summary,

            cleaning=cleaning,

            anomalies=anomalies,

            features=features,

            backtests=backtests,

            submission_validation=(
                submission_validation
            ),

            # No independently verified real-data
            # calibration report exists yet.
            calibration_verified=False,
        )

        store.write_frame(

            "forecasts/forecast_p10_p50_p90.parquet",

            forecasts,
        )

        store.write_frame(

            "forecasts/forecast_candidates.parquet",

            output["candidates"],
        )

        store.write_frame(

            "forecasts/forecast_hierarchy.parquet",

            output["aggregates"],
        )

        store.write_frame(

            "forecasts/model_selection.parquet",

            output["selected"],
        )

        # Copy the pinned backtest metrics to this run
        # so dashboard evaluation remains consistent.

        metrics = read_verified_artifact(
            self.root,

            backtests,

            "forecasts/backtest_metrics.parquet",
        )

        store.write_frame(

            "forecasts/backtest_metrics.parquet",

            metrics,
        )

        store.write_json(

            "reports/forecast_validation.json",

            json_safe({
                **summary,
                **release,
            }),
        )

        store.write_json(

            "reports/submission_validation.json",

            submission_validation,
        )

        name = (

            "submission.csv"

            if release["production_ready"]

            else "submission.preview.csv"
        )

        path = store.resolve(name)

        builder.write(
            submission,
            keys,
            path,
        )

        store.register(
            name,
            path,
            rows=len(submission),
        )

        manifest["summary"] = json_safe({

            **summary,

            "submission_rows":
                len(submission),

            "submission_valid":
                submission_validation["valid"],

            "submission_kind": (
                "official"

                if release["production_ready"]

                else "preview"
            ),
        })

        manifest["ready_for_production"] = (
            release["production_ready"]
        )

        manifest["blockers"] = (
            release["blockers"]
        )

        manifest["status"] = (

            "completed"

            if release["production_ready"]

            else "completed_provisional"
        )


def main():

    parser = argparse.ArgumentParser(
        description="Celeris final forecast pipeline"
    )

    parser.add_argument(
        "--allow-provisional",
        action="store_true",
    )

    args = parser.parse_args()

    result = ForecastRunner().run(
        allow_provisional=args.allow_provisional,
    )

    print(
        json.dumps(
            result,
            indent=2,
        )
    )

    if result["status"] == "failed":

        raise SystemExit(1)


if __name__ == "__main__":

    main()
