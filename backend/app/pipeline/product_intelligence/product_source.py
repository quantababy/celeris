
from pathlib import Path

import pandas as pd
import pyarrow.parquet as pq
import yaml

from app.core.config import settings

from app.services.analytics_service import (
    AnalyticsService,
    AnalyticsUnavailable,
    USABLE,
)

from app.pipeline.anomalies.contracts import (
    safe_path,
    verify_fingerprint,
)

from app.pipeline.forecasting.runner import (
    verify_lineage,
    final_inference_name,
)

from app.pipeline.product_intelligence.contracts import (
    require_columns,
    prepare_history,
    month_start,
)


class ProductSourceUnavailable(ValueError):
    pass


class ProductSourceAdapter:

    def __init__(
        self,
        root=None,
        config=None,
        pipeline_path=None,
        features_path=None,
        anomalies_path=None,
    ):

        self.root = Path(
            root or settings.OUTPUT_DIR
        )

        self.analytics = AnalyticsService(
            self.root
        )

        self.config = config or {}

        config_dir = (
            settings.BASE_DIR / "config"
        )

        self.pipeline_path = Path(
            pipeline_path
            or config_dir / "pipeline.yaml"
        )

        self.features_path = Path(
            features_path
            or config_dir / "features.yaml"
        )

        self.anomalies_path = Path(
            anomalies_path
            or config_dir / "anomalies.yaml"
        )

    @staticmethod
    def usable(manifest):

        return bool(
            manifest
            and manifest.get("status")
                in USABLE
        )

    @staticmethod
    def read_configuration(
        path,
        metadata,
    ):

        if metadata is None:

            raise ProductSourceUnavailable(
                "Configuration fingerprint unavailable"
            )

        verify_fingerprint(
            path,
            metadata,
        )

        config = yaml.safe_load(
            path.read_text(
                encoding="utf-8"
            )
        )

        verify_fingerprint(
            path,
            metadata,
        )

        if not isinstance(config, dict):

            raise ValueError(
                "Invalid source configuration"
            )

        return config

    def read_artifact(
        self,
        manifest,
        name,
        maximum_rows,
    ):

        if not self.usable(manifest):

            raise ProductSourceUnavailable(
                "Usable analytical manifest required"
            )

        metadata = manifest.get(
            "artifacts", {}
        ).get(name)

        if metadata is None:

            raise ProductSourceUnavailable(
                f"Artifact unavailable: {name}"
            )

        path = safe_path(
            self.root,
            metadata["path"],
        )

        verify_fingerprint(
            path,
            metadata,
        )

        parquet = pq.ParquetFile(path)

        rows = parquet.metadata.num_rows

        if rows > maximum_rows:

            raise ValueError(
                f"Artifact row limit exceeded: {name}"
            )

        if (
            metadata.get("rows") is not None
            and metadata["rows"] != rows
        ):

            raise ValueError(
                f"Artifact row count mismatch: {name}"
            )

        result = parquet.read().to_pandas()

        verify_fingerprint(
            path,
            metadata,
        )

        return result

    def source_configuration(
        self,
        cleaning,
        anomalies,
        features=None,
    ):

        pipeline = self.read_configuration(

            self.pipeline_path,

            cleaning.get(
                "configuration_fingerprints",
                {},
            ).get("pipeline"),
        )

        anomaly_config = self.read_configuration(

            self.anomalies_path,

            anomalies.get(
                "configuration_fingerprint"
            ),
        )

        feature_config = None

        if self.usable(features):

            feature_config = self.read_configuration(

                self.features_path,

                features.get(
                    "configuration_fingerprints",
                    {},
                ).get("features"),
            )

        # General schema confirmation alone does not
        # establish historical metadata availability.

        master_confirmed = bool(

            pipeline.get(
                "contracts_confirmed", False
            )

            and feature_config is not None

            and feature_config.get(
                "lifecycle", {}
            ).get(
                "master_availability_confirmed",
                False,
            )

            and feature_config.get(
                "release", {}
            ).get(
                "historical_availability_confirmed",
                False,
            )
        )

        stockout_contracts_confirmed = bool(

            anomaly_config.get(
                "source_contracts", {}
            ).get(
                "stockouts_confirmed",
                False,
            )

            and anomaly_config.get(
                "stockouts", {}
            ).get(
                "contracts_confirmed",
                False,
            )

            and cleaning.get(
                "source_fingerprints", {}
            ).get("stockouts")
        )

        stockout_coverage_confirmed = bool(

            stockout_contracts_confirmed

            and anomaly_config.get(
                "release", {}
            ).get(
                "stockout_coverage_confirmed",
                False,
            )
        )

        return {

            "pipeline": pipeline,

            "anomalies": anomaly_config,

            "features": feature_config,

            "master_contracts_confirmed":
                master_confirmed,

            "stockout_contracts_confirmed":
                stockout_contracts_confirmed,

            "stockout_coverage_confirmed":
                stockout_coverage_confirmed,
        }

    def load(
        self,
        run_id=None,
        allow_provisional=False,
    ):

        manifests = self.analytics.manifests()

        cleaning = manifests["cleaning"]
        anomalies = manifests["anomalies"]
        features = manifests["features"]

        if not (

            self.usable(cleaning)

            and self.usable(anomalies)
        ):

            raise ProductSourceUnavailable(
                "Complete WS1 and WS2 first"
            )

        if anomalies.get(
            "upstream_run_id"
        ) != cleaning["run_id"]:

            raise ProductSourceUnavailable(
                "Product source lineage mismatch"
            )

        if (

            run_id is not None

            and run_id != anomalies["run_id"]
        ):

            raise ProductSourceUnavailable(
                "Demand run changed; refresh report"
            )

        provisional = not all([

            cleaning.get(
                "ready_for_forecasting", False
            ),

            anomalies.get(
                "ready_for_features", False
            ),

            cleaning["status"] == "completed",

            anomalies["status"] == "completed",
        ])

        if provisional and not (

            allow_provisional

            and self.config.get(
                "sources", {}
            ).get("allow_provisional", True)
        ):

            raise ProductSourceUnavailable(
                "Explicit provisional authorization required"
            )

        feature_compatible = bool(

            self.usable(features)

            and features.get(
                "upstream_run_id"
            ) == anomalies["run_id"]

            and features.get(
                "cleaning_run_id"
            ) == cleaning["run_id"]
        )

        configuration = self.source_configuration(

            cleaning,

            anomalies,

            features if feature_compatible else None,
        )

        limits = self.config.get(
            "limits", {}
        )

        master = self.read_artifact(

            cleaning,

            "clean/sku_master_clean.parquet",

            limits.get(
                "maximum_master_rows", 10000
            ),
        )

        history = self.read_artifact(

            anomalies,

            "clean/demand_unconstrained.parquet",

            limits.get(
                "maximum_history_rows", 2000000
            ),
        )

        unresolved = self.read_artifact(

            cleaning,

            "clean/unresolved_records.parquet",

            limits.get(
                "maximum_history_rows", 2000000
            ),
        )

        accounting = self.read_artifact(

            anomalies,

            "reports/stockout_report.parquet",

            limits.get(
                "maximum_history_rows", 2000000
            ),
        )

        require_columns(
            master,
            {"SKU_ID"},
        )

        history = prepare_history(
            history
        )

        if history.empty or master.empty:

            raise ProductSourceUnavailable(
                "Product analytics inputs are empty"
            )

        origin = month_start(
            history["Date"].max()
        )

        # Invalid or unconfirmed source coverage
        # must not be inferred from row counts.

        warnings = []

        if not configuration[
            "master_contracts_confirmed"
        ]:

            warnings.append(
                "Historical master availability unverified"
            )

        if not configuration[
            "stockout_contracts_confirmed"
        ]:

            warnings.append(
                "Stockout accounting contracts unverified"
            )

        if not configuration[
            "stockout_coverage_confirmed"
        ]:

            warnings.append(
                "Stockout source coverage unverified"
            )

        return {

            "master": master,

            "history": history,

            "unresolved": unresolved,

            "accounting": accounting,

            "as_of": origin,

            "manifests": manifests,

            "configuration": configuration,

            "feature_compatible": feature_compatible,

            "provenance": {

                "cleaning_run_id":
                    cleaning["run_id"],

                "demand_run_id":
                    anomalies["run_id"],

                "feature_run_id": (

                    features["run_id"]

                    if feature_compatible

                    else None
                ),

                "provisional": provisional,

                "production_ready": False,
            },

            "warnings": warnings,
        }

    def forecast_context(
        self,
        context,
    ):

        manifests = context["manifests"]

        forecast = manifests["forecasting"]

        if not self.usable(forecast):

            return {

                "available": False,

                "reason":
                    "Forecast artifacts unavailable",
            }

        try:

            verify_lineage(

                manifests["cleaning"],

                manifests["anomalies"],

                manifests["features"],

                manifests["backtesting"],
            )

        except ValueError as error:

            return {

                "available": False,

                "reason": str(error),
            }

        for stage in [

            "cleaning",

            "anomalies",

            "features",

            "backtesting",
        ]:

            if forecast.get(
                "upstream_runs", {}
            ).get(stage) != manifests[stage]["run_id"]:

                return {

                    "available": False,

                    "reason":
                        "Forecast lineage mismatch",
                }

        limit = self.config.get(
            "forecast_exposure", {}
        ).get(
            "maximum_forecast_rows",
            100000,
        )

        forecasts = self.read_artifact(

            forecast,

            "forecasts/forecast_p10_p50_p90.parquet",

            limit,
        )

        inference = self.read_artifact(

            manifests["features"],

            final_inference_name(
                manifests["features"]
            ),

            limit,
        )

        candidates = None

        if self.config.get(
            "coldstart_evidence", {}
        ).get(
            "include_candidate_evidence",
            True,
        ):

            candidates = self.read_artifact(

                forecast,

                "forecasts/forecast_candidates.parquet",

                limit * 20,
            )

        return {

            "available": True,

            "run_id":
                forecast["run_id"],

            "provisional": not forecast.get(
                "ready_for_production", False
            ),

            "forecasts": forecasts,

            "inference": inference,

            "candidates": candidates,
        }

    def revalidate(
        self,
        context,
        include_forecast=False,
    ):

        current = self.analytics.manifests()

        stages = [

            "cleaning",

            "anomalies",
        ]

        if context["feature_compatible"]:

            stages.append("features")

        if include_forecast:

            stages.extend([
                "features",
                "backtesting",
                "forecasting",
            ])

        for stage in set(stages):

            previous = context[
                "manifests"
            ][stage]

            latest = current[stage]

            if latest != previous:

                raise ProductSourceUnavailable(
                    f"{stage} manifest changed during analysis"
                )

        names = {

            "cleaning": [

                "clean/sku_master_clean.parquet",

                "clean/unresolved_records.parquet",
            ],

            "anomalies": [

                "clean/demand_unconstrained.parquet",

                "reports/stockout_report.parquet",
            ],
        }

        if include_forecast:

            names["features"] = [

                final_inference_name(
                    current["features"]
                ),
            ]

            names["forecasting"] = [

                "forecasts/forecast_p10_p50_p90.parquet",
            ]

            if self.config.get(
                "coldstart_evidence", {}
            ).get(
                "include_candidate_evidence", True
            ):

                names["forecasting"].append(
                    "forecasts/forecast_candidates.parquet"
                )

        for stage, artifacts in names.items():

            for name in artifacts:

                metadata = current[stage][
                    "artifacts"
                ][name]

                verify_fingerprint(

                    safe_path(
                        self.root,
                        metadata["path"],
                    ),

                    metadata,
                )

        verify_fingerprint(

            self.pipeline_path,

            current["cleaning"][
                "configuration_fingerprints"
            ]["pipeline"],
        )

        verify_fingerprint(

            self.anomalies_path,

            current["anomalies"][
                "configuration_fingerprint"
            ],
        )

        if context["feature_compatible"]:

            verify_fingerprint(

                self.features_path,

                current["features"][
                    "configuration_fingerprints"
                ]["features"],
            )

        return True
