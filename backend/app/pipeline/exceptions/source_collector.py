
from copy import deepcopy
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID

import yaml

from app.core.config import settings

from app.services.analytics_service import (
    AnalyticsService,
)

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.anomalies.contracts import (
    verify_fingerprint,
    safe_path,
)

from app.pipeline.product_intelligence.artifacts import (
    read_product_manifest,
)

from app.pipeline.procurement.artifacts import (
    read_procurement_manifest,
)

from app.pipeline.exceptions.contracts import (
    Source,
)

from app.pipeline.exceptions.engine import (
    ExceptionEngine,
)

from app.pipeline.exceptions.identity import (
    stable_hash,
)

from app.pipeline.exceptions.source_registry import (
    ExceptionSourceRegistry,
    ExceptionSourceUnavailable,
    ExceptionSourceIntegrityError,
)

from app.pipeline.exceptions.source_lineage import (
    ExceptionLineageValidator,
    ExceptionConfigurationVerifier,
)

from app.pipeline.exceptions.quality_adapter import (
    QualityExceptionAdapter,
)

from app.pipeline.exceptions.anomaly_adapter import (
    DemandAnomalyExceptionAdapter,
)

from app.pipeline.exceptions.forecast_adapter import (
    ForecastExceptionAdapter,
)

from app.pipeline.exceptions.procurement_adapter import (
    ProcurementExceptionAdapter,
)

from app.pipeline.exceptions.lifecycle_adapter import (
    LifecycleExceptionAdapter,
)

from app.pipeline.exceptions.stockout_adapter import (
    StockoutExceptionAdapter,
)


SOURCE_DEPENDENCIES = {

    "data_quality": (
        "cleaning",
    ),

    "demand_anomaly": (
        "cleaning",
        "anomalies",
    ),

    "forecast": (

        "cleaning",

        "anomalies",

        "features",

        "backtesting",

        "forecasting",
    ),

    "procurement": (

        "cleaning",

        "anomalies",

        "features",

        "backtesting",

        "forecasting",
    ),

    "lifecycle": (

        "cleaning",

        "anomalies",
    ),

    "stockout": (

        "cleaning",

        "anomalies",
    ),
}


class ExceptionSourceCollector:

    def __init__(
        self,
        root=None,
        config_path=None,
        config_dir=None,
        configuration_overrides=None,
        raw_dir=None,
    ):

        self.root = Path(
            root or settings.OUTPUT_DIR
        )

        self.config_path = Path(

            config_path

            or settings.BASE_DIR

            / "config"

            / "exceptions.yaml"
        )

        self.config_dir = Path(

            config_dir

            or settings.BASE_DIR

            / "config"
        )

        self.configuration_overrides = (
            configuration_overrides or {}
        )

        self.raw_dir = Path(raw_dir or settings.RAW_DIR)

        self.analytics = AnalyticsService(
            self.root
        )

        self.product_root = (
            self.root / "product_intelligence"
        )

        self.procurement_root = (
            self.root / "procurement"
        )

    def configuration(self):

        metadata = fingerprint_file(
            self.config_path
        )

        config = yaml.safe_load(

            self.config_path.read_text(
                encoding="utf-8"
            )
        )

        verify_fingerprint(

            self.config_path,

            metadata,
        )

        if not isinstance(config, dict):

            raise ValueError(
                "Invalid exception configuration"
            )

        return config, metadata

    @staticmethod
    def normalize_plan_id(value):

        if value is None:
            return None

        try:

            return UUID(
                str(value)
            ).hex

        except (
            ValueError,
            TypeError,
            AttributeError,
        ) as error:

            raise ValueError(
                "Invalid procurement plan ID"
            ) from error

    def load_snapshot(
        self,
        plan_id=None,
    ):

        manifests = self.analytics.manifests()

        product = read_product_manifest(
            self.root
        )

        procurement = (

            read_procurement_manifest(

                self.procurement_root,

                plan_id,
            )

            if plan_id is not None

            else None
        )

        return deepcopy({

            "upstream": manifests,

            "product_intelligence":
                product,

            "procurement":
                procurement,
        })

    @staticmethod
    def source_configuration(
        config,
        source,
    ):

        settings_for_source = config.get(
            "sources", {}
        ).get(
            source,
            {},
        )

        return {

            "enabled": settings_for_source.get(
                "enabled",
                True,
            ),

            "maximum_rows": settings_for_source.get(
                "maximum_rows",
                100000,
            ),
        }

    @staticmethod
    def check_artifact_ownership(
        root,
        manifest,
        identifier,
    ):

        artifacts = manifest.get(
            "artifacts"
        )

        if not isinstance(
            artifacts,
            dict,
        ):

            raise ExceptionSourceIntegrityError(
                "Missing registered artifact inventory"
            )

        expected = safe_path(

            Path(root),

            f"runs/{identifier}",
        ).resolve()

        for metadata in artifacts.values():

            if not isinstance(metadata, dict):

                raise ExceptionSourceIntegrityError(
                    "Invalid artifact metadata"
                )

            try:

                path = safe_path(

                    Path(root),

                    metadata["path"],
                ).resolve()

            except (
                ValueError,
                KeyError,
                TypeError,
            ) as error:

                raise ExceptionSourceIntegrityError(
                    "Invalid artifact path"
                ) from error

            if not path.is_relative_to(
                expected
            ):

                raise ExceptionSourceIntegrityError(
                    "Registered artifact belongs "
                    "to a different analytical run"
                )

    def verify_dependencies(
        self,
        source,
        lineage,
        verifier,
    ):

        for stage in SOURCE_DEPENDENCIES[
            source
        ]:

            manifest = lineage.require(
                stage
            )

            verifier.verify_manifest(

                stage,

                manifest,
            )

    def verify_product_dependencies(
        self,
        manifest,
        lineage,
        verifier,
    ):

        lineage.product_intelligence(
            manifest
        )

        verifier.verify_manifest(

            "product_intelligence",

            manifest,
        )

        provenance = manifest["provenance"]

        fields = {

            "features":
                "feature_run_id",

            "backtesting":
                "backtest_run_id",

            "forecasting":
                "forecast_run_id",
        }

        for stage, field in fields.items():

            if provenance.get(field):

                verifier.verify_manifest(

                    stage,

                    lineage.require(stage),
                )

    def collect_procurement(
        self,
        registry,
        lineage,
        verifier,
        snapshot,
        plan_id,
        maximum_rows,
    ):

        if plan_id is None:

            raise ExceptionSourceUnavailable(
                "Explicit procurement plan selection required"
            )

        manifest = lineage.procurement(

            snapshot["procurement"],

            plan_id,
        )

        verifier.verify_manifest(

            "procurement",

            manifest,
        )

        self.check_artifact_ownership(

            self.procurement_root,

            manifest,

            plan_id,
        )

        from app.pipeline.exceptions.scenario_lineage import ProcurementDemandLineage

        guard = ProcurementDemandLineage(
            self.root, lineage, verifier, registry.allow_provisional,
            raw_dir=self.raw_dir,
        )
        provenance = guard.verify(manifest)
        result = ProcurementExceptionAdapter(
            registry, maximum_rows=maximum_rows,
        ).collect(self.procurement_root, manifest)
        result["demand_guard"] = guard
        result["demand_lineage"] = provenance
        return result

    def collect_source(
        self,
        source,
        registry,
        lineage,
        verifier,
        snapshot,
        config,
        plan_id,
        maximum_rows,
    ):

        if source == "data_quality":

            manifest = lineage.cleaning()

            root = self.root

            adapter = QualityExceptionAdapter(

                registry,

                maximum_rows=maximum_rows,
            )

        elif source == "demand_anomaly":

            manifest = lineage.anomalies()

            root = self.root

            adapter = DemandAnomalyExceptionAdapter(

                registry,

                maximum_rows=maximum_rows,
            )

        elif source == "forecast":

            manifest = lineage.forecasting()

            root = self.root

            adapter = ForecastExceptionAdapter(

                registry,

                maximum_rows=maximum_rows,

                review_config=config.get(
                    "forecast_review", {}
                ),
            )

        elif source == "procurement":

            # Validate the complete forecast chain
            # before consuming saved recommendations.

            lineage.forecasting()

            self.verify_dependencies(

                source,

                lineage,

                verifier,
            )

            return self.collect_procurement(

                registry,

                lineage,

                verifier,

                snapshot,

                plan_id,

                maximum_rows,
            )

        elif source in {

            "lifecycle",

            "stockout",
        }:

            manifest = snapshot[
                "product_intelligence"
            ]

            self.verify_product_dependencies(

                manifest,

                lineage,

                verifier,
            )

            root = self.product_root

            adapter_class = (

                LifecycleExceptionAdapter

                if source == "lifecycle"

                else StockoutExceptionAdapter
            )

            adapter = adapter_class(

                registry,

                maximum_rows=maximum_rows,
            )

        else:

            raise ValueError(
                f"Unknown exception source: {source}"
            )

        self.verify_dependencies(

            source,

            lineage,

            verifier,
        )

        self.check_artifact_ownership(

            root,

            manifest,

            manifest["run_id"],
        )

        return adapter.collect(

            root,

            manifest,
        )

    @staticmethod
    def coverage_gaps(
        coverage,
        reports,
    ):

        gaps = []

        available = {

            item["source"]

            for item in coverage

            if item["status"] == "collected"
        }

        for item in coverage:

            if item["status"] != "collected":

                gaps.append({

                    "source":
                        item["source"],

                    "reason":
                        item["reason"],
                })

        # A13 anomalies are excluded by the
        # anomaly adapter in favor of stockout
        # intelligence.

        if (

            "demand_anomaly" in available

            and "stockout" not in available
        ):

            gaps.append({

                "source": "stockout",

                "reason": (
                    "A13 anomaly review is excluded "
                    "from demand anomalies; dedicated "
                    "stockout evidence unavailable"
                ),
            })

        lifecycle = reports.get(
            "lifecycle", {}
        )

        excluded = lifecycle.get(
            "excluded_signals", {}
        )

        ownership = {

            "historical_stockout":
                "stockout",

            "incomplete_forecast":
                "forecast",
        }

        for signal, count in excluded.items():

            owner = ownership.get(
                signal
            )

            if owner not in available:

                gaps.append({

                    "source": owner,

                    "reason": (

                        f"{count} excluded lifecycle "

                        f"{signal} signals require "

                        "dedicated source coverage"
                    ),
                })

        return gaps

    def collect(
        self,
        allow_provisional=False,
        procurement_plan_id=None,
    ):

        started = datetime.now(
            timezone.utc
        )

        config, configuration_hash = (
            self.configuration()
        )

        plan_id = self.normalize_plan_id(
            procurement_plan_id
        )

        release = config.get(
            "release", {}
        )

        if allow_provisional and not release.get(
            "allow_provisional_sources",
            False,
        ):

            raise ExceptionSourceUnavailable(
                "Provisional exception sources disabled"
            )

        snapshot = self.load_snapshot(
            plan_id
        )

        lineage = ExceptionLineageValidator(
            snapshot["upstream"]
        )

        registry = ExceptionSourceRegistry(

            allow_provisional=allow_provisional,
        )

        verifier = ExceptionConfigurationVerifier(

            self.config_dir,

            overrides=self.configuration_overrides,
        )

        coverage = []

        reports = {}

        signals = []

        maximum_signals = config.get(

            "limits", {}

        ).get(

            "maximum_input_signals",

            500000,
        )

        if maximum_signals < 1:

            raise ValueError(
                "Invalid exception signal limit"
            )

        for item in Source:

            source = item.value

            source_config = (
                self.source_configuration(

                    config,

                    source,
                )
            )

            row = {

                "source": source,

                "status": "unavailable",

                "reason": None,

                "run_id": None,

                "source_rows": None,

                "emitted_signals": None,

                "skipped_rows": None,

                "provisional": None,
            }

            if not source_config["enabled"]:

                row["status"] = "disabled"

                row["reason"] = (
                    "Source disabled by configuration"
                )

                coverage.append(row)

                continue

            if (
                source == "procurement"
                and plan_id is None
            ):

                row["status"] = "not_selected"

                row["reason"] = (
                    "No procurement plan selected"
                )

                coverage.append(row)

                continue

            try:

                result = self.collect_source(

                    source,

                    registry,

                    lineage,

                    verifier,

                    snapshot,

                    config,

                    plan_id,

                    source_config[
                        "maximum_rows"
                    ],
                )

            except ExceptionSourceUnavailable as error:

                row["reason"] = str(error)

            else:

                if (

                    len(signals)

                    + len(result["signals"])

                    > maximum_signals
                ):

                    raise ValueError(
                        "Global exception signal "
                        "limit exceeded"
                    )

                signals.extend(
                    result["signals"]
                )

                reports[source] = result

                row.update({

                    "status": "collected",

                    "reason": None,

                    "run_id": result["run_id"],

                    "source_rows":
                        result["source_rows"],

                    "emitted_signals":
                        result["emitted_signals"],

                    "skipped_rows":
                        result["skipped_rows"],

                    "provisional":
                        result["provisional"],
                })

            coverage.append(row)

        collected_count = sum(

            item["status"] == "collected"

            for item in coverage
        )

        if collected_count == 0:

            raise ExceptionSourceUnavailable(
                "No usable exception sources available"
            )

        gaps = self.coverage_gaps(

            coverage,

            reports,
        )

        verification = config.get(
            "source_verification", {}
        )

        if gaps and not verification.get(

            "allow_partial_source_availability",

            True,
        ):

            raise ExceptionSourceUnavailable(
                "Complete exception source "
                "availability required"
            )

        engine_result = ExceptionEngine(

            config=config

        ).run(signals)

        # Revalidate all inspected source files,
        # source configurations and manifests.

        demand_guard = reports.get("procurement", {}).get("demand_guard")
        registry.revalidate()

        verifier.revalidate()

        verify_fingerprint(

            self.config_path,

            configuration_hash,
        )

        current = self.load_snapshot(
            plan_id
        )

        lineage.revalidate(
            current["upstream"]
        )

        if stable_hash(snapshot) != stable_hash(
            current
        ):

            raise ExceptionSourceIntegrityError(
                "Analytical source snapshot changed "
                "during exception collection"
            )

        if demand_guard is not None:
            demand_guard.revalidate()

        finished = datetime.now(
            timezone.utc
        )

        return {

            **engine_result,

            "summary": {

                **engine_result["summary"],

                "configured_sources":
                    len(coverage),

                "collected_sources":
                    collected_count,

                "complete_source_availability":
                    not gaps,

                "source_coverage_verified":
                    False,

                "production_ready": False,

                "automatic_actions": False,
            },

            "source_coverage": coverage,

            "coverage_gaps": gaps,

            "source_inventory":
                registry.inventory(),

            "configuration_inventory":
                verifier.inventory(),

            "configuration_fingerprint":
                configuration_hash,

            "source_snapshot":
                lineage.snapshot(),

            "product_run_id": (

                snapshot["product_intelligence"]
                .get("run_id")

                if snapshot["product_intelligence"]

                else None
            ),

            "procurement_plan_id":
                plan_id,

            **({"procurement_demand_lineage": reports["procurement"]["demand_lineage"]}
               if demand_guard is not None else {}),

            "started_at":
                started.isoformat(),

            "finished_at":
                finished.isoformat(),

            "duration_seconds": (

                finished - started

            ).total_seconds(),

            "production_ready": False,

            "automatic_actions": False,
        }
