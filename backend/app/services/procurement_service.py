
import json

from datetime import datetime, timezone
from pathlib import Path
from threading import Lock
from uuid import uuid4

import duckdb
import pandas as pd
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
    read_forecast_manifest,
    json_safe,
)

from app.pipeline.procurement.planning_contracts import (
    DemandSource,
    ProcurementPlanRequest,
)

from app.pipeline.procurement.inventory_source import (
    InventorySourceAdapter,
)

from app.pipeline.procurement.forecast_adapter import (
    ProcurementForecastAdapter,
    ProcurementUnavailable,
)

from app.pipeline.procurement.engine import (
    ProcurementEngine,
)

from app.pipeline.procurement.comparison import (
    compare_procurement,
)

from app.pipeline.procurement.artifacts import (
    ProcurementArtifactStore,
    read_procurement_manifest,
)


def flatten_recommendations(results):

    records = []

    for item in results["items"]:

        inventory = item["inventory"]

        supplier = item["supplier"]

        policy = item["policy"]

        order = item["order"]

        risk = item["risk"]

        demand = item["lead_time_demand"]

        records.append({

            "sku": item["sku"],

            "region": item["region"],

            "as_of": item["as_of"],

            "on_hand":
                inventory["on_hand"],

            "on_order":
                inventory["on_order"],

            "backorders":
                inventory["backorders"],

            "lead_time_days":
                supplier["lead_time_days"],

            "review_days":
                supplier["review_days"],

            "lead_time_demand":
                demand["demand_units"],

            "forecast_coverage":
                demand["coverage"],

            "safety_stock":
                item["lead_time_safety_stock"][
                    "units"
                ],

            "inventory_position":
                policy["inventory_position"],

            "reorder_point":
                policy["reorder_point"],

            "target_inventory":
                policy["target_inventory"],

            "raw_order_quantity":
                policy["raw_order_quantity"],

            "recommended_units":
                order["recommended_units"],

            "unfulfilled_units":
                order["unfulfilled_units"],

            "estimated_cost":
                order["estimated_cost"],

            "currency":
                order["currency"],

            "order_status":
                order["status"],

            "risk_status":
                risk["status"],

            "priority":
                risk["priority"],

            "physical_stock_gap":
                risk["lead_time_stock_gap"],

            "excess_inventory_position":
                risk["excess_inventory_position"],
        })

    return pd.DataFrame(records)


class ProcurementService:

    def __init__(
        self,
        root=None,
        config_path=None,
    ):

        self.root = Path(

            root or settings.OUTPUT_DIR
        )

        self.plan_root = (
            self.root / "procurement"
        )

        self.config_path = Path(

            config_path

            or settings.BASE_DIR

            / "config"

            / "procurement.yaml"
        )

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

        if not config.get(
            "planning", {}
        ).get(
            "enabled", False
        ):

            raise ProcurementUnavailable(
                "Procurement planning disabled"
            )

        return config, metadata

    def dimensions(self):

        config, _ = self.configuration()

        adapter = ProcurementForecastAdapter(

            self.root,

            config=config,
        )

        try:

            manifest, _, _ = (
                adapter.scenarios.baseline()
            )

        except ValueError as error:

            raise ProcurementUnavailable(
                str(error)
            ) from error

        source = DemandSource(

            kind="baseline",

            baseline_run_id=manifest["run_id"],
        )

        context = adapter.load(

            source,

            allow_provisional=True,
        )

        frame = context["baseline"]

        series = frame[
            ["SKU_ID", "Region"]
        ].drop_duplicates()

        return {

            "run_id":
                manifest["run_id"],

            "provisional":
                context["provenance"][
                    "provisional"
                ],

            "origin":
                context["provenance"][
                    "origin"
                ],

            "start":
                str(frame["Target_Date"].min().date()),

            "end":
                str(frame["Target_Date"].max().date()),

            "series":
                series.to_dict(
                    orient="records"
                ),

            "inventory_source":
                "planner_supplied",

            "production_ready":
                False,
        }

    
    def available_scenarios(self):

        import re

        from app.services.scenario_service import (
            ScenarioService,
        )

        config, _ = self.configuration()

        adapter = ProcurementForecastAdapter(
            self.root,
            config=config,
        )

        try:

            baseline, _, metadata = (
                adapter.scenarios.baseline()
            )

        except ValueError as error:

            raise ProcurementUnavailable(
                str(error)
            ) from error

        scenario_service = ScenarioService(
            self.root
        )

        directory = (
            self.root
            / "scenarios"
            / "runs"
        )

        items = []

        skipped = 0

        methods = {
            "planner_assumption":
                "direct_scenario",

            "frozen_model_delta":
                "macro_scenario",
        }

        if directory.exists():

            for folder in directory.iterdir():

                if (
                    not folder.is_dir()
                    or folder.is_symlink()
                    or not re.fullmatch(
                        r"[a-f0-9]{32}",
                        folder.name,
                    )
                ):
                    continue

                try:

                    manifest = scenario_service.get(
                        folder.name
                    )

                    if manifest.get(
                        "status"
                    ) != "completed":
                        continue

                    if manifest.get(
                        "baseline_run_id"
                    ) != baseline["run_id"]:
                        continue

                    if manifest.get(
                        "baseline_sha256"
                    ) != metadata["sha256"]:
                        continue

                    kind = methods.get(
                        manifest.get("method")
                    )

                    if kind is None:
                        continue

                    switch = (
                        "allow_direct_scenarios"

                        if kind == "direct_scenario"

                        else "allow_macro_scenarios"
                    )

                    if not config.get(
                        "planning", {}
                    ).get(switch, True):
                        continue

                    artifact = manifest[
                        "artifacts"
                    ]["records.parquet"]

                    path = safe_path(
                        self.root / "scenarios",
                        artifact["path"],
                    )

                    verify_fingerprint(
                        path,
                        artifact,
                    )

                    items.append({

                        "scenario_id":
                            manifest["scenario_id"],

                        "name":
                            manifest["name"],

                        "kind": kind,

                        "baseline_run_id":
                            manifest["baseline_run_id"],

                        "finished_at":
                            manifest.get("finished_at"),

                        "provisional":
                            manifest.get(
                                "baseline_provisional",
                                True,
                            ),

                        "demand_delta_pct":
                            manifest.get(
                                "summary", {}
                            ).get("delta_pct"),
                    })

                except (
                    ValueError,
                    FileNotFoundError,
                    KeyError,
                    OSError,
                ):

                    skipped += 1

        items.sort(

            key=lambda item:
                item["finished_at"] or "",

            reverse=True,
        )

        return {

            "baseline_run_id":
                baseline["run_id"],

            "total": len(items),

            "skipped_invalid": skipped,

            "items": items[:100],
        }


    def run(self, request):

        request = (
            ProcurementPlanRequest.model_validate(
                request
            )
        )

        if not self.lock.acquire(
            blocking=False
        ):

            raise RuntimeError(
                "Procurement planning already running"
            )

        try:

            return self.execute(
                request
            )

        finally:

            self.lock.release()

    def execute(self, request):

        started = datetime.now(
            timezone.utc
        )

        config, config_hash = (
            self.configuration()
        )

        inventory = InventorySourceAdapter(
            config
        ).prepare(request)

        adapter = ProcurementForecastAdapter(

            self.root,

            config=config,
        )

        context = adapter.load(

            request.source,

            allow_provisional=(
                request.allow_provisional
            ),
        )

        first_month = context[
            "baseline"
        ]["Target_Date"].min()

        last_month = context[
            "baseline"
        ]["Target_Date"].max()

        last_day = (
            last_month
            + pd.offsets.MonthEnd(0)
        )

        planning_date = pd.Timestamp(
            request.planning_date
        )

        if not (

            first_month
            <= planning_date
            <= last_day
        ):

            raise ValueError(
                "Planning date outside forecast horizon"
            )

        selected = ProcurementEngine(

            context["selected"],

            config=config,
        ).batch(

            inventory["records"]
        )

        baseline = None

        comparison = None

        if (

            request.compare_with_baseline

            and request.source.kind != "baseline"
        ):

            baseline = ProcurementEngine(

                context["baseline"],

                config=config,
            ).batch(

                inventory["records"]
            )

            comparison = compare_procurement(

                baseline,

                selected,
            )

        adapter.revalidate(

            request.source,

            context,
        )

        verify_fingerprint(

            self.config_path,

            config_hash,
        )

        identifier = uuid4().hex

        store = ProcurementArtifactStore(

            self.plan_root,

            identifier,
        )

        store.write_json(

            "plan_definition.json",

            request.model_dump(
                mode="json"
            ),
        )

        store.write_json(

            "summary.json",

            json_safe(
                selected["summary"]
            ),
        )

        store.write_json(

            "detailed_results.json",

            json_safe(
                selected["items"]
            ),
        )

        recommendations = (
            flatten_recommendations(
                selected
            )
        )

        store.write_parquet(

            "recommendations.parquet",

            recommendations,
        )

        if comparison is not None:

            store.write_json(

                "baseline_results.json",

                json_safe(baseline),
            )

            store.write_parquet(

                "comparison.parquet",

                pd.DataFrame(
                    comparison["items"]
                ),
            )

            store.write_json(

                "comparison_summary.json",

                json_safe(
                    comparison["summary"]
                ),
            )

        finished = datetime.now(
            timezone.utc
        )

        return store.publish({

            "plan_id":
                identifier,

            "name":
                request.name,

            "status":
                "completed",

            "planning_date":
                str(request.planning_date),

            "source":
                context["provenance"],

            "inventory_source":
                inventory["metadata"],

            "summary":
                selected["summary"],

            "comparison_summary": (

                comparison["summary"]

                if comparison is not None

                else None
            ),

            "configuration_fingerprint":
                config_hash,

            "started_at":
                started.isoformat(),

            "finished_at":
                finished.isoformat(),

            "duration_seconds":

                (finished - started)
                .total_seconds(),

            "production_ready":
                False,

            "automatic_purchase_order":
                False,

            "warnings": [

                "Inventory inputs are planner supplied",

                "Inbound timing is not verified",

                "Recommendations require approval",

                "No purchase orders have been placed",
            ],
        })

    def get(self, plan_id):

        manifest = read_procurement_manifest(

            self.plan_root,

            plan_id,
        )

        if manifest is None:

            raise FileNotFoundError(
                "Procurement plan unavailable"
            )

        current = read_forecast_manifest(
            self.root
        )

        return {

            **manifest,

            "baseline_is_latest": bool(

                current

                and current.get("run_id")

                == manifest["source"][
                    "baseline_run_id"
                ]
            ),
        }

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
                "Procurement report unavailable"
            )

        path = safe_path(

            self.plan_root,

            metadata["path"],
        )

        verify_fingerprint(

            path,

            metadata,
        )

        return path

    def results(
        self,
        plan_id,
        report="recommendations",
        priority=None,
        limit=100,
        offset=0,
    ):

        allowed = {

            "recommendations",

            "comparison",
        }

        if report not in allowed:

            raise ValueError(
                "Invalid procurement report"
            )

        if (
            not 1 <= limit <= 500

            or offset < 0
        ):

            raise ValueError(
                "Invalid pagination"
            )

        if priority is not None:

            if report != "recommendations":

                raise ValueError(
                    "Priority filter unsupported for comparison"
                )

            if priority not in {

                "high",

                "medium",

                "review",

                "normal",

                "unclassified",
            }:

                raise ValueError(
                    "Invalid priority filter"
                )

        manifest = self.get(
            plan_id
        )

        path = self.artifact(

            manifest,

            f"{report}.parquet",
        )

        where = ""

        parameters = [str(path)]

        if priority is not None:

            where = "WHERE priority = ?"

            parameters.append(
                priority
            )

        ordering = (

            """
            CASE priority
                WHEN 'high' THEN 1
                WHEN 'medium' THEN 2
                WHEN 'review' THEN 3
                WHEN 'unclassified' THEN 4
                ELSE 5
            END,
            sku,
            region
            """

            if report == "recommendations"

            else "sku, region"
        )

        with duckdb.connect(
            ":memory:"
        ) as db:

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
                ORDER BY {ordering}
                LIMIT ? OFFSET ?
                """,

                parameters + [
                    limit,
                    offset,
                ],

            ).df()

        self.artifact(

            manifest,

            f"{report}.parquet",
        )

        return {

            "plan_id":
                manifest["plan_id"],

            "report":
                report,

            "total":
                total,

            "limit":
                limit,

            "offset":
                offset,

            "items":

                json.loads(

                    frame.to_json(

                        orient="records",

                        date_format="iso",
                    )
                ),
        }


procurement_service = ProcurementService()
