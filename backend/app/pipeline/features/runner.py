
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

from app.pipeline.anomalies.contracts import (
    read_verified_artifact,
    load_verified_source,
    map_columns,
    safe_path,
    verify_fingerprint,
)

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.features.artifacts import (
    FeatureArtifactStore,
)

from app.pipeline.features.builder import (
    AdvancedFeatureBuilder,
)

from app.pipeline.features.contracts import (
    prepare_history,
)

from app.pipeline.features.partitioning import (
    origin_batches,
    compact_features,
)

from app.pipeline.features.registry import (
    FeatureRegistry,
)

from app.pipeline.features.backtesting import (
    BacktestDatasetBuilder,
)

from app.pipeline.drivers.builder import (
    MacroFeatureBuilder,
)

from app.pipeline.drivers.availability import (
    REQUIRED_COLUMNS as MACRO_COLUMNS,
)


class FeatureRunner:

    def __init__(
        self,
        raw_dir=None,
        output_dir=None,
        config_path=None,
        drivers_path=None,
    ):

        self.raw_dir = Path(
            raw_dir or settings.RAW_DIR
        )

        self.output_dir = Path(
            output_dir or settings.OUTPUT_DIR
        )

        self.config_path = Path(
            config_path
            or settings.BASE_DIR
            / "config"
            / "features.yaml"
        )

        self.drivers_path = Path(
            drivers_path
            or settings.BASE_DIR
            / "config"
            / "drivers.yaml"
        )

    @staticmethod
    def load_config(path):

        with path.open(
            encoding="utf-8"
        ) as file:

            return yaml.safe_load(file)

    def run(self):

        started = datetime.now(timezone.utc)

        run_id = uuid4().hex

        store = FeatureArtifactStore(
            self.output_dir,
            run_id,
        )

        manifest = {
            "run_id": run_id,
            "stage": "WS3",
            "status": "running",
            "started_at": started.isoformat(),

            "upstream_run_id": None,
            "cleaning_run_id": None,

            "ready_for_training": False,

            "summary": {},
            "blockers": [],
        }

        try:

            config_hash = fingerprint_file(
                self.config_path
            )

            drivers_hash = fingerprint_file(
                self.drivers_path
            )

            config = self.load_config(
                self.config_path
            )

            drivers = self.load_config(
                self.drivers_path
            )

            manifest["configuration_fingerprints"] = {
                "features": config_hash,
                "drivers": drivers_hash,
            }

            upstream = read_anomaly_manifest(
                self.output_dir
            )

            cleaning = read_latest_manifest(
                self.output_dir
            )

            if upstream:

                manifest["upstream_run_id"] = (
                    upstream["run_id"]
                )

            if cleaning:

                manifest["cleaning_run_id"] = (
                    cleaning["run_id"]
                )

            usable = {
                "completed",
                "completed_provisional",
            }

            if (
                upstream is None
                or cleaning is None
                or upstream["status"] not in usable
                or cleaning["status"] not in usable
            ):

                manifest["status"] = (
                    "awaiting_upstream"
                )

                manifest["blockers"].append(
                    "Usable WS1 and WS2 artifacts required"
                )

            elif upstream["upstream_run_id"] != (
                cleaning["run_id"]
            ):

                manifest["status"] = (
                    "awaiting_upstream"
                )

                manifest["blockers"].append(
                    "WS2 does not reference latest WS1 run"
                )

            elif (
                upstream["status"]
                == "completed_provisional"

                and not config.get(
                    "release", {}
                ).get(
                    "allow_provisional_ws2", False
                )
            ):

                manifest["status"] = (
                    "awaiting_upstream"
                )

                manifest["blockers"].append(
                    "Provisional WS2 not permitted"
                )

            else:

                self.execute(
                    store,
                    manifest,
                    upstream,
                    cleaning,
                    config,
                    drivers,
                )

                verify_fingerprint(
                    self.config_path,
                    config_hash,
                )

                verify_fingerprint(
                    self.drivers_path,
                    drivers_hash,
                )

                # Revalidate raw source provenance.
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

                manifest["status"] = (
                    "completed_provisional"
                )

        except Exception as error:

            manifest["status"] = "failed"

            manifest["blockers"].append(
                f"{type(error).__name__}: {error}"
            )

        finished = datetime.now(timezone.utc)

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
        upstream,
        cleaning,
        config,
        drivers,
    ):

        history = read_verified_artifact(
            self.output_dir,
            upstream,
            "clean/demand_unconstrained.parquet",
        )

        master = read_verified_artifact(
            self.output_dir,
            cleaning,
            "clean/sku_master_clean.parquet",
        )

        sources = config.get("sources", {})

        keys = load_verified_source(
            self.raw_dir,
            cleaning,
            sources.get("test_source", "test"),
        )

        if keys is None:

            raise ValueError(
                "Verified forecast-key source missing"
            )

        keys = map_columns(
            keys,

            sources.get(
                "test_columns", {}
            ),

            {"Date", "SKU_ID", "Region"},
        )

        keys = keys[
            ["Date", "SKU_ID", "Region"]
        ].copy()

        builder = AdvancedFeatureBuilder(
            config=config
        )

        origin = pd.Timestamp(
            config["history"]["end"]
        ).to_period("M").to_timestamp()

        history = history.copy()

        history["Date"] = pd.to_datetime(
            history["Date"],
            errors="raise",
        ).dt.to_period("M").dt.to_timestamp()

        history = history.loc[
            history["Date"].le(origin)
        ].copy()

        targets = prepare_history(
            history,
            **builder.availability,
        )

        # Conservative portfolio aggregate:
        # only complete months across the
        # represented monthly rows.
        grouped = targets.groupby(
            "Date"
        )["history_demand"]

        portfolio = grouped.sum(
            min_count=1
        ).where(
            grouped.count().eq(
                grouped.size()
            )
        )

        macro = pd.DataFrame(
            columns=sorted(MACRO_COLUMNS)
        )

        if drivers.get(
            "availability", {}
        ).get(
            "contracts_confirmed", False
        ):

            source = load_verified_source(
                self.raw_dir,
                cleaning,
                sources.get(
                    "macro_source", "macro"
                ),
            )

            if source is None:

                raise ValueError(
                    "Confirmed macro source unavailable"
                )

            macro = map_columns(
                source,
                sources.get("macro_columns", {}),
                MACRO_COLUMNS,
            )

        macro_builder = MacroFeatureBuilder(
            macro,
            config=drivers,
        )

        registry = FeatureRegistry()

        execution = config.get(
            "execution", {}
        )

        reports = []

        def enrich(
            frame,
            training_as_of=None,
        ):

            result, report = macro_builder.build(
                frame,
                portfolio,
                demand_delay_months=builder.delay,
            )

            builder.validator.validate(
                result,
                training_as_of=training_as_of,
            )

            # Explicit categorical typing prevents
            # null-only batches from defining a
            # numeric schema for categorical fields.
            categories = {
                "demand_class",
                "Product_Family",
                "lifecycle_stage",
            }

            for column in (
                builder.validator.feature_columns(
                    result
                )
            ):

                if column in categories:

                    result[column] = (
                        result[column].astype("string")
                    )

                else:

                    result[column] = pd.to_numeric(
                        result[column],
                        errors="raise",
                    ).astype("Float64")

            result = registry.align(result)

            if execution.get(
                "compact_float_features", True
            ):

                result = compact_features(
                    result,
                    registry.columns,
                )

            if not report.empty:

                reports.append(report)

            return result

        # Calculate global hierarchy before batching.
        snapshots = builder.snapshots(
            history,
            master,
            origin,
        )

        training_rows = 0
        partitions = 0

        batches = origin_batches(
            snapshots,

            horizon=builder.origins.horizon,

            batch_origins=execution.get(
                "batch_origins", 3
            ),

            maximum_batch_rows=execution.get(
                "maximum_batch_rows", 250000
            ),
        )

        for batch in batches:

            training = builder.origins.training(
                batch,
                targets,
                as_of=origin,
                label_delay_months=builder.delay,
            )

            if training.empty:
                continue

            training = enrich(
                training,
                training_as_of=origin,
            )

            name = (
                "features/origin_features/"
                f"part-{partitions:05d}.parquet"
            )

            store.write_parquet(
                name,
                training,
            )

            training_rows += len(training)
            partitions += 1

        if not training_rows:

            raise ValueError(
                "No eligible training rows"
            )

        inference = builder.inference(
            history,
            master,
            keys,
            origin=origin,
        )

        inference = enrich(inference)

        store.write_parquet(
            "features/inference_features.parquet",
            inference,
        )

        backtests = BacktestDatasetBuilder(
            builder,
            history,
            master,
        )

        fold_summary = []

        for value in config.get(
            "backtesting", {}
        ).get("origins", []):

            fold = pd.Timestamp(
                value
            ).strftime("%Y-%m")

            X, labels = backtests.evaluation(
                value
            )

            X = enrich(X)

            store.write_parquet(
                f"features/backtests/{fold}/"
                "inference.parquet",
                X,
            )

            store.write_parquet(
                f"features/backtests/{fold}/"
                "labels.parquet",
                labels,
            )

            fold_summary.append({
                "origin": fold,
                "evaluation_rows": len(X),

                "label_cutoff": str(
                    (
                        pd.Timestamp(value)
                        - pd.DateOffset(
                            months=builder.delay
                        )
                    ).date()
                ),

                "maximum_horizon": int(
                    X["Horizon"].max()
                ),
            })

        from app.pipeline.drivers.leadlag import (
            REPORT_COLUMNS,
        )

        if reports:

            driver_report = pd.concat(
                reports,
                ignore_index=True,
            ).drop_duplicates(
                ["Origin", "Indicator", "Lag"]
            )

        else:

            driver_report = pd.DataFrame(
                columns=[
                    *REPORT_COLUMNS,
                    "Selected",
                ]
            )

        store.write_parquet(
            "reports/macro_driver_report.parquet",
            driver_report,
        )

        store.write_json(
            "features/feature_registry.json",
            registry.export(),
        )

        manifest["summary"] = {
            "training_rows": training_rows,
            "training_partitions": partitions,
            "inference_rows": len(inference),

            "feature_count": len(
                registry.columns
            ),

            "macro_feature_count": sum(
                name.startswith("macro_")
                for name in registry.columns
            ),

            "macro_relationships": len(
                driver_report
            ),

            "backtest_folds": fold_summary,
        }

        if not upstream.get(
            "ready_for_features", False
        ):

            manifest["blockers"].append(
                "WS2 release gates remain unresolved"
            )

        if not sources.get(
            "test_contract_confirmed", False
        ):

            manifest["blockers"].append(
                "Forecast key contract unverified"
            )

        if not config.get(
            "release", {}
        ).get(
            "historical_availability_confirmed",
            False,
        ):

            manifest["blockers"].append(
                "Historical source availability unverified"
            )

        if not drivers.get(
            "availability", {}
        ).get(
            "contracts_confirmed", False
        ):

            manifest["blockers"].append(
                "Macroeconomic source contracts unverified"
            )

        # Never promote provisional historical
        # features to production-ready training data.
        manifest["ready_for_training"] = False


def main():

    parser = argparse.ArgumentParser(
        description="Celeris WS3 feature pipeline"
    )

    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=settings.RAW_DIR,
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=settings.OUTPUT_DIR,
    )

    args = parser.parse_args()

    result = FeatureRunner(
        raw_dir=args.raw_dir,
        output_dir=args.output_dir,
    ).run()

    print(
        json.dumps(
            result,
            indent=2,
            ensure_ascii=False,
        )
    )

    if result["status"] == "failed":

        raise SystemExit(1)


if __name__ == "__main__":
    main()
