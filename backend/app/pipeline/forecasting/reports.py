
import argparse
import json

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd
import yaml

from app.core.config import settings

from app.pipeline.cleaning.artifacts import (
    ArtifactStore,
    read_latest_manifest,
)

from app.pipeline.anomalies.artifacts import (
    read_anomaly_manifest,
)

from app.pipeline.anomalies.contracts import (
    read_verified_artifact,
    safe_path,
    verify_fingerprint,
)

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.ingestion.runner import (
    atomic_write_json,
)

from app.pipeline.forecasting.dataset_loader import (
    BacktestDatasetLoader,
)

from app.pipeline.forecasting.backtesting import (
    RollingBacktester,
)

from app.pipeline.forecasting.evaluation import (
    common_cohort,
    evaluate_models,
)


class BacktestArtifactStore(ArtifactStore):

    def publish(self, manifest):

        result = {
            **manifest,

            "artifacts":
                self.artifacts.copy(),
        }

        atomic_write_json(
            self.run_dir
            / "backtest_manifest.json",

            result,
        )

        atomic_write_json(
            self.root
            / "reports"
            / "backtest_manifest.json",

            result,
        )

        return result


def persist_reports(
    store,
    results,
):

    predictions = results[
        "predictions"
    ]

    store.write_parquet(
        "forecasts/backtest_predictions.parquet",

        predictions,
    )

    combined = []

    for name, frame in results[
        "metrics"
    ].items():

        store.write_parquet(
            f"reports/backtests/{name}.parquet",

            frame,
        )

        item = frame.copy()

        item["Report_Level"] = name

        combined.append(item)

    metrics = pd.concat(
        combined,
        ignore_index=True,
    )

    store.write_parquet(
        "forecasts/backtest_metrics.parquet",

        metrics,
    )

    # Restrict the primary comparison to
    # full-coverage candidates.
    portfolio = results[
        "metrics"
    ]["portfolio"]

    eligible = portfolio.loc[
        portfolio["coverage"].eq(1),

        "Model",
    ].tolist()

    cohort = common_cohort(
        predictions,
        eligible,
    )

    comparison = evaluate_models(
        cohort
    )

    store.write_parquet(
        "reports/backtests/common_cohort.parquet",

        comparison,
    )

    holdout = predictions.loc[
        predictions["Fold_Type"].eq(
            "holdout"
        )
    ]

    holdout_cohort = common_cohort(
        holdout,
        eligible,
    )

    holdout_report = evaluate_models(
        holdout_cohort
    )

    store.write_parquet(
        "reports/backtests/holdout_common_cohort.parquet",

        holdout_report,
    )

    ablations = results[
        "ablation_predictions"
    ]

    if not ablations.empty:

        store.write_parquet(
            "reports/backtests/macro_ablation_predictions.parquet",

            ablations,
        )

        ablation_metrics = []

        for model in [
            "lightgbm_tweedie",
            "lightgbm_hurdle",
        ]:

            shared = common_cohort(
                ablations,
                [
                    model,
                    f"{model}_no_macro",
                ],
            )

            report = evaluate_models(
                shared,
                ["Origin"],
            )

            if not report.empty:

                ablation_metrics.append(
                    report
                )

        if ablation_metrics:

            store.write_parquet(
                "reports/backtests/macro_ablation_metrics.parquet",

                pd.concat(
                    ablation_metrics,
                    ignore_index=True,
                ),
            )

    store.write_json(
        "reports/backtests/folds.json",

        results["folds"],
    )

    return {
        "fold_count": len(
            results["folds"]
        ),

        "prediction_rows": len(
            predictions
        ),

        "candidate_count": int(
            predictions["Model"].nunique()
        ),

        "full_coverage_candidates": len(
            eligible
        ),

        "common_cohort_rows": len(
            cohort
        ),
    }


class BacktestRunner:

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

    def run(
        self,
        allow_provisional=False,
    ):

        started = datetime.now(
            timezone.utc
        )

        run_id = uuid4().hex

        store = BacktestArtifactStore(
            self.root,
            run_id,
        )

        manifest = {
            "run_id": run_id,

            "stage": "WS4_BACKTEST",

            "status": "running",

            "started_at":
                started.isoformat(),

            "ready_for_production": False,

            "upstream_run_id": None,

            "summary": {},

            "blockers": [],
        }

        try:

            config_hash = fingerprint_file(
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

            features = yaml.safe_load(
                self.features_path.read_text(
                    encoding="utf-8"
                )
            )

            manifest[
                "configuration_fingerprints"
            ] = {
                "forecasting": config_hash,
                "features": feature_hash,
            }

            backtesting = dict(
                config.get(
                    "backtesting", {}
                )
            )

            if allow_provisional:

                backtesting[
                    "allow_provisional_experiments"
                ] = True

            from app.pipeline.features.artifacts import (
                read_feature_manifest,
            )

            upstream = read_feature_manifest(
                self.root
            )

            anomaly = read_anomaly_manifest(
                self.root
            )

            cleaning = read_latest_manifest(
                self.root
            )

            if (
                upstream is None

                or anomaly is None

                or cleaning is None

                or upstream["status"] not in {
                    "completed",
                    "completed_provisional",
                }

                or anomaly["status"] not in {
                    "completed",
                    "completed_provisional",
                }

                or cleaning["status"] not in {
                    "completed",
                    "completed_provisional",
                }
            ):

                manifest["status"] = (
                    "awaiting_upstream"
                )

                manifest["blockers"].append(
                    "Usable WS1, WS2 and WS3 "
                    "artifacts required"
                )

            elif (
                upstream["upstream_run_id"]
                != anomaly["run_id"]

                or upstream["cleaning_run_id"]
                != cleaning["run_id"]

                or anomaly["upstream_run_id"]
                != cleaning["run_id"]
            ):

                manifest["status"] = (
                    "awaiting_upstream"
                )

                manifest["blockers"].append(
                    "Upstream artifact lineage mismatch"
                )

            elif (
                not upstream.get(
                    "ready_for_training", False
                )

                and not backtesting.get(
                    "allow_provisional_experiments",
                    False,
                )
            ):

                manifest["status"] = (
                    "awaiting_upstream"
                )

                manifest["blockers"].append(
                    "WS3 production training gate closed"
                )

            else:

                manifest["upstream_run_id"] = (
                    upstream["run_id"]
                )

                expected_feature_hash = (
                    upstream[
                        "configuration_fingerprints"
                    ]["features"]
                )

                verify_fingerprint(
                    self.features_path,

                    expected_feature_hash,
                )

                loader = BacktestDatasetLoader(
                    self.root,
                    config=backtesting,
                )

                if loader.manifest["run_id"] != (
                    upstream["run_id"]
                ):

                    raise ValueError(
                        "WS3 run changed during initialization"
                    )

                history = read_verified_artifact(
                    self.root,
                    anomaly,

                    "clean/demand_unconstrained.parquet",
                )

                from app.pipeline.features.builder import (
                    AdvancedFeatureBuilder,
                )

                feature_builder = (
                    AdvancedFeatureBuilder(
                        config=features
                    )
                )

                engine = RollingBacktester(
                    config=config,

                    availability=(
                        feature_builder.availability
                    ),

                    publication_delay_months=(
                        feature_builder.delay
                    ),
                )

                results = engine.run(
                    loader,
                    history,
                )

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

                verify_fingerprint(
                    self.config_path,
                    config_hash,
                )

                verify_fingerprint(
                    self.features_path,
                    feature_hash,
                )

                manifest["summary"] = (
                    persist_reports(
                        store,
                        results,
                    )
                )

                manifest["status"] = (
                    "completed_provisional"
                )

                manifest["blockers"].append(
                    "Production release and historical "
                    "data-vintage validation pending"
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


def main():

    parser = argparse.ArgumentParser(
        description="Celeris rolling-origin backtesting"
    )

    parser.add_argument(
        "--allow-provisional",
        action="store_true",

        help=(
            "Allow experimental evaluation "
            "of provisional WS3 artifacts"
        ),
    )

    args = parser.parse_args()

    manifest = BacktestRunner().run(
        allow_provisional=args.allow_provisional
    )

    print(
        json.dumps(
            manifest,
            indent=2,
            ensure_ascii=False,
        )
    )

    if manifest["status"] == "failed":

        raise SystemExit(1)


if __name__ == "__main__":

    main()
