
from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from uuid import uuid4
import json

import duckdb
import yaml

from app.core.config import settings

from app.pipeline.anomalies.contracts import (
    safe_path,
    verify_fingerprint,
)

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.forecasting.artifacts import (
    json_safe,
)

from app.pipeline.product_intelligence.product_source import (
    ProductSourceAdapter,
    ProductSourceUnavailable,
)

from app.pipeline.product_intelligence.engine import (
    ProductIntelligenceEngine,
)

from app.pipeline.product_intelligence.forecast_exposure import (
    LifecycleForecastExposure,
)

from app.pipeline.product_intelligence.coldstart_evidence import (
    ColdStartEvidence,
)

from app.pipeline.product_intelligence.reporting import (
    build_operational_queue,
    build_report_summary,
)

from app.pipeline.product_intelligence.artifacts import (
    ProductIntelligenceArtifactStore,
    read_product_manifest,
)


REPORTS = {

    "products": (
        "lifecycle/products.parquet",
        ["SKU_ID"],
        ["SKU_ID"],
    ),

    "portfolio": (
        "lifecycle/portfolio.parquet",
        ["SKU_ID", "Region"],
        ["SKU_ID", "Region"],
    ),

    "transitions": (
        "lifecycle/transitions.parquet",
        ["Region"],
        ["Successor_SKU", "Region"],
    ),

    "exposure": (
        "lifecycle/forecast_exposure.parquet",
        ["SKU_ID", "Region"],
        ["SKU_ID", "Region"],
    ),

    "coldstart": (
        "lifecycle/coldstart_evidence.parquet",
        ["SKU_ID", "Region"],
        ["SKU_ID", "Region"],
    ),

    "lifecycle_review": (
        "lifecycle/review_queue.parquet",
        ["SKU_ID", "Region", "priority"],
        ["SKU_ID", "Region", "signal"],
    ),

    "stockout_monthly": (
        "stockouts/monthly.parquet",
        [],
        ["Date"],
    ),

    "stockout_series": (
        "stockouts/series.parquet",
        ["SKU_ID", "Region"],
        ["SKU_ID", "Region"],
    ),

    "stockout_review": (
        "stockouts/review.parquet",
        ["SKU_ID", "Region", "stockout_category"],
        ["Date", "SKU_ID", "Region"],
    ),

    "stockout_records": (
        "stockouts/records.parquet",
        ["SKU_ID", "Region", "stockout_category"],
        ["Date", "SKU_ID", "Region"],
    ),
}


class ProductIntelligenceService:

    def __init__(
        self,
        root=None,
        config_path=None,
        source_adapter=None,
    ):

        self.root = Path(
            root or settings.OUTPUT_DIR
        )

        self.report_root = (
            self.root / "product_intelligence"
        )

        self.config_path = Path(

            config_path

            or settings.BASE_DIR

            / "config"

            / "product_intelligence.yaml"
        )

        self.source_adapter = source_adapter

        self.lock = Lock()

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
                "Invalid product intelligence configuration"
            )

        if not config.get(
            "reporting", {}
        ).get("enabled", False):

            raise ProductSourceUnavailable(
                "Product intelligence reporting disabled"
            )

        return config, metadata

    def adapter(self, config):

        if self.source_adapter is not None:

            self.source_adapter.config = config

            return self.source_adapter

        return ProductSourceAdapter(
            root=self.root,
            config=config,
        )

    def latest(self, run_id=None):

        result = read_product_manifest(
            self.root,
            run_id,
        )

        if result is None:

            raise FileNotFoundError(
                "Product intelligence report unavailable"
            )

        if result.get("status") not in {
            "completed",
            "completed_provisional",
        }:

            raise ProductSourceUnavailable(
                "Product intelligence report incomplete"
            )

        return result

    def current_lineage(self, manifest):

        from app.services.analytics_service import (
            AnalyticsService,
        )

        current = AnalyticsService(
            self.root
        ).manifests()

        source = manifest.get(
            "provenance", {}
        )

        mapping = {

            "cleaning":
                "cleaning_run_id",

            "anomalies":
                "demand_run_id",

            "features":
                "feature_run_id",

            "forecasting":
                "forecast_run_id",

            "backtesting":
                "backtest_run_id",
        }

        stale = []

        for stage, field in mapping.items():

            expected = source.get(field)

            if expected is None:
                continue

            latest = current.get(stage)

            if (
                latest is None

                or latest.get("run_id") != expected
            ):

                stale.append(stage)

        return {

            "current":
                not stale,

            "changed_stages":
                stale,
        }

    def status(self):

        config, _ = self.configuration()

        adapter = self.adapter(config)

        manifests = adapter.analytics.manifests()

        cleaning = manifests.get("cleaning")
        anomalies = manifests.get("anomalies")

        historical_available = bool(

            adapter.usable(cleaning)

            and adapter.usable(anomalies)

            and anomalies.get(
                "upstream_run_id"
            ) == cleaning["run_id"]
        )

        report = read_product_manifest(
            self.root
        )

        return {

            "historical_available":
                historical_available,

            "forecast_manifest_available":

                adapter.usable(
                    manifests.get("forecasting")
                ),

            "cleaning_run_id": (

                cleaning.get("run_id")

                if cleaning else None
            ),

            "demand_run_id": (

                anomalies.get("run_id")

                if anomalies else None
            ),

            "latest_report": (

                {
                    "run_id": report["run_id"],

                    "status": report["status"],

                    "as_of": report["as_of"],

                    "finished_at":
                        report["finished_at"],

                    "lineage":
                        self.current_lineage(report),
                }

                if report else None
            ),

            "source_artifacts_validated": False,

            "blockers": (

                []

                if historical_available

                else [
                    "Complete compatible WS1 and WS2 runs first"
                ]
            ),

            "production_ready": False,
        }

    def run(
        self,
        allow_provisional=False,
        include_forecast=True,
        demand_run_id=None,
    ):

        if not self.lock.acquire(
            blocking=False
        ):

            raise RuntimeError(
                "Product intelligence analysis already running"
            )

        try:

            return self.execute(

                allow_provisional=allow_provisional,

                include_forecast=include_forecast,

                demand_run_id=demand_run_id,
            )

        finally:

            self.lock.release()

    def execute(
        self,
        allow_provisional=False,
        include_forecast=True,
        demand_run_id=None,
    ):

        started = datetime.now(
            timezone.utc
        )

        config, config_hash = (
            self.configuration()
        )

        adapter = self.adapter(
            config
        )

        source = adapter.load(

            run_id=demand_run_id,

            allow_provisional=allow_provisional,
        )

        historical = ProductIntelligenceEngine(
            config=config
        ).run(

            master=source["master"],

            history=source["history"],

            as_of=source["as_of"],

            unresolved=source["unresolved"],

            master_contracts_confirmed=source[
                "configuration"
            ][
                "master_contracts_confirmed"
            ],
        )

        exposure = None
        coldstart = None

        forecast_status = {

            "available": False,

            "reason": "Forecast enrichment not requested",
        }

        provenance = dict(
            source["provenance"]
        )

        warnings = list(
            source["warnings"]
        ) + list(
            historical["warnings"]
        )

        reporting = config.get(
            "reporting", {}
        )

        forecast_requested = (

            include_forecast

            and reporting.get(
                "include_forecast_enrichment",
                True,
            )
        )

        if forecast_requested:

            future = adapter.forecast_context(
                source
            )

            if future["available"]:

                if (

                    future["provisional"]

                    and not allow_provisional
                ):

                    forecast_status = {

                        "available": False,

                        "reason":
                            "Provisional forecast not authorized",
                    }

                else:

                    exposure = LifecycleForecastExposure(

                        **config.get(
                            "forecast_exposure",
                            {},
                        )

                    ).run(

                        future["forecasts"],

                        historical["lifecycle"],

                        expected_origin=source["as_of"],
                    )

                    coldstart = ColdStartEvidence(

                        **config.get(
                            "coldstart_evidence",
                            {},
                        )

                    ).run(

                        future["inference"],

                        future["forecasts"],

                        candidates=future["candidates"],
                    )

                    forecast_status = {

                        "available": True,

                        "run_id": future["run_id"],

                        "provisional":
                            future["provisional"],

                        "reason": None,
                    }

                    provenance.update({

                        "forecast_run_id":
                            future["run_id"],

                        "backtest_run_id":

                            source["manifests"][
                                "backtesting"
                            ]["run_id"],

                        "provisional": bool(

                            provenance["provisional"]

                            or future["provisional"]
                        ),
                    })

            else:

                forecast_status = {

                    "available": False,

                    "reason":
                        future["reason"],
                }

        if not forecast_status["available"]:

            warnings.append(
                forecast_status["reason"]
            )

        queue = build_operational_queue(

            historical["review_queue"],

            exposure,

            coldstart,
        )

        summary = build_report_summary(

            historical,

            exposure,

            coldstart,

            queue,

            provenance,

            forecast_status,
        )

        identifier = uuid4().hex

        store = ProductIntelligenceArtifactStore(

            self.report_root,

            identifier,
        )

        frames = {

            "lifecycle/products.parquet":
                historical["lifecycle"],

            "lifecycle/portfolio.parquet":
                historical["portfolio"],

            "lifecycle/transitions.parquet":
                historical["transitions"],

            "lifecycle/review_queue.parquet":
                queue,

            "stockouts/monthly.parquet":
                historical["stockouts"]["monthly"],

            "stockouts/series.parquet":
                historical["stockouts"]["series"],

            "stockouts/review.parquet":
                historical["stockouts"]["review"],
        }

        if reporting.get(
            "persist_historical_records",
            True,
        ):

            frames["stockouts/records.parquet"] = (
                historical["stockouts"]["records"]
            )

        if reporting.get(
            "persist_forecast_evidence",
            True,
        ):

            if exposure is not None:

                frames[
                    "lifecycle/forecast_exposure.parquet"
                ] = exposure["items"]

            if coldstart is not None:

                frames[
                    "lifecycle/coldstart_evidence.parquet"
                ] = coldstart["items"]

        for name, frame in frames.items():

            store.write_frame(
                name,
                frame,
            )

        store.write_json(

            "summary.json",

            json_safe(summary),
        )

        store.write_json(

            "source_provenance.json",

            json_safe({

                **provenance,

                "master_contracts_confirmed":

                    source["configuration"][
                        "master_contracts_confirmed"
                    ],

                "stockout_contracts_confirmed":

                    source["configuration"][
                        "stockout_contracts_confirmed"
                    ],

                "stockout_coverage_confirmed":

                    source["configuration"][
                        "stockout_coverage_confirmed"
                    ],
            }),
        )

        # Verify source stability after calculations
        # and artifact writing, before publication.

        adapter.revalidate(

            source,

            include_forecast=(
                forecast_status["available"]
            ),
        )

        verify_fingerprint(

            self.config_path,

            config_hash,
        )

        finished = datetime.now(
            timezone.utc
        )

        return store.publish({

            "run_id": identifier,

            "stage": "WS5_PRODUCT_INTELLIGENCE",

            "status": (

                "completed_provisional"

                if provenance["provisional"]

                else "completed"
            ),

            "as_of": str(
                source["as_of"].date()
            ),

            "provenance": provenance,

            "forecast_status": forecast_status,

            "summary": summary,

            "configuration_fingerprint":
                config_hash,

            "started_at":
                started.isoformat(),

            "finished_at":
                finished.isoformat(),

            "duration_seconds": (

                finished - started

            ).total_seconds(),

            "warnings": list(
                dict.fromkeys(warnings)
            ),

            "production_ready": False,

            "automatic_actions": False,

        }, latest_root=(

            self.root

            if reporting.get(
                "publish_latest_manifest",
                True,
            )

            else None
        ))

    def artifact(
        self,
        manifest,
        name,
    ):

        metadata = manifest.get(
            "artifacts", {}
        ).get(name)

        if metadata is None:

            raise FileNotFoundError(
                "Requested analytical report unavailable"
            )

        path = safe_path(

            self.report_root,

            metadata["path"],
        )

        expected_directory = (

            self.report_root

            / "runs"

            / manifest["run_id"]
        ).resolve()

        if not path.resolve().is_relative_to(
            expected_directory
        ):

            raise ValueError(
                "Artifact belongs to a different report run"
            )

        verify_fingerprint(

            path,

            metadata,
        )

        return path

    def checked_manifest(
        self,
        run_id=None,
        allow_stale=False,
    ):

        manifest = self.latest(
            run_id
        )

        lineage = self.current_lineage(
            manifest
        )

        if (
            not lineage["current"]
            and not allow_stale
        ):

            raise ProductSourceUnavailable(
                "Analytical report is stale; rerun analysis"
            )

        return manifest, lineage

    def summary(
        self,
        section=None,
        run_id=None,
        allow_stale=False,
    ):

        manifest, lineage = (
            self.checked_manifest(

                run_id,

                allow_stale,
            )
        )

        path = self.artifact(

            manifest,

            "summary.json",
        )

        summary = json.loads(

            path.read_text(
                encoding="utf-8"
            )
        )

        self.artifact(

            manifest,

            "summary.json",
        )

        if section is not None:

            if section not in summary:

                raise ValueError(
                    "Invalid summary section"
                )

            summary = summary[
                section
            ]

        return {

            "run_id": manifest["run_id"],

            "as_of": manifest["as_of"],

            "provenance":
                manifest["provenance"],

            "lineage": lineage,

            "summary": summary,

            "forecast_status":
                manifest["forecast_status"],

            "production_ready": False,
        }

    def records(
        self,
        report,
        run_id=None,
        limit=50,
        offset=0,
        allow_stale=False,
        **filters,
    ):

        if report not in REPORTS:

            raise ValueError(
                "Invalid product intelligence report"
            )

        config, _ = self.configuration()

        maximum = min(

            500,

            config.get(
                "reporting", {}
            ).get(
                "maximum_page_size",
                500,
            ),
        )

        if not 1 <= limit <= maximum:

            raise ValueError(
                "Invalid report page size"
            )

        if offset < 0:

            raise ValueError(
                "Invalid report offset"
            )

        manifest, lineage = (
            self.checked_manifest(

                run_id,

                allow_stale,
            )
        )

        name, allowed, ordering = (
            REPORTS[report]
        )

        path = self.artifact(

            manifest,

            name,
        )

        clauses = []

        parameters = [
            str(path)
        ]

        for field, value in filters.items():

            if value is None:
                continue

            if field not in allowed:

                raise ValueError(
                    f"Unsupported report filter: {field}"
                )

            clauses.append(
                f'"{field}" = ?'
            )

            parameters.append(value)

        where = (

            "WHERE " + " AND ".join(clauses)

            if clauses

            else ""
        )

        order = ", ".join(

            f'"{column}"'

            for column in ordering
        )

        if report == "lifecycle_review":

            order = (

                "CASE priority "

                "WHEN 'high' THEN 0 "

                "WHEN 'medium' THEN 1 "

                "ELSE 2 END, "

                + order
            )

        if report == "stockout_review":

            order = '"Date" DESC, "SKU_ID", "Region"'

        with duckdb.connect(
            ":memory:"
        ) as db:

            db.execute(
                "SET memory_limit = '2GB'"
            )

            db.execute(
                "SET threads = 4"
            )

            total = db.execute(

                f"""
                SELECT COUNT(*)
                FROM read_parquet(?)
                {where}
                """,

                parameters,

            ).fetchone()[0]

            frame = db.execute(

                f"""
                SELECT *
                FROM read_parquet(?)
                {where}
                ORDER BY {order}
                LIMIT ? OFFSET ?
                """,

                parameters + [
                    limit,
                    offset,
                ],

            ).df()

        self.artifact(

            manifest,

            name,
        )

        return {

            "run_id":
                manifest["run_id"],

            "report": report,

            "lineage": lineage,

            "total": total,

            "limit": limit,

            "offset": offset,

            "items": json.loads(

                frame.to_json(

                    orient="records",

                    date_format="iso",
                )
            ),
        }

    def dimensions(
        self,
        run_id=None,
        allow_stale=False,
    ):

        manifest, lineage = (
            self.checked_manifest(

                run_id,

                allow_stale,
            )
        )

        path = self.artifact(

            manifest,

            "lifecycle/portfolio.parquet",
        )

        with duckdb.connect(
            ":memory:"
        ) as db:

            frame = db.execute(

                """
                SELECT DISTINCT SKU_ID, Region
                FROM read_parquet(?)
                ORDER BY SKU_ID, Region
                """,

                [str(path)],

            ).df()

        self.artifact(

            manifest,

            "lifecycle/portfolio.parquet",
        )

        return {

            "run_id": manifest["run_id"],

            "lineage": lineage,

            "skus": sorted(
                frame["SKU_ID"].unique().tolist()
            ),

            "regions": sorted(
                frame["Region"].unique().tolist()
            ),

            "series": frame.to_dict(
                orient="records"
            ),
        }


product_intelligence_service = (
    ProductIntelligenceService()
)
