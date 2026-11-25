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

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.anomalies.artifacts import (
    AnomalyArtifactStore,
)

from app.pipeline.anomalies.contracts import (
    read_verified_artifact,
    load_verified_source,
    map_columns,
    safe_path,
    verify_fingerprint,
)

from app.pipeline.anomalies.scoring import (
    AnomalyEngine,
)

from app.pipeline.anomalies.events import (
    EventAttributor,
    REQUIRED_EVENT_COLUMNS,
)

from app.pipeline.anomalies.stockouts import (
    StockoutEngine,
    REQUIRED_COLUMNS,
)

from app.pipeline.anomalies.reconstruction import (
    DemandReconstructor,
)

from app.pipeline.anomalies.resolution import (
    AnomalyResolver,
)

from app.pipeline.anomalies.quality import (
    QualityAnomalyExtractor,
)

from app.pipeline.anomalies.cycles import (
    OrderingCycleDetector,
    apply_cycle_evidence,
)


KEYS = ["Date", "SKU_ID", "Region"]


def counts(series: pd.Series) -> dict:

    return {
        str(key): int(value)
        for key, value in series.value_counts().items()
    }


def nullable_sum(series: pd.Series):

    value = series.sum(min_count=1)

    return (
        None
        if pd.isna(value)
        else float(value)
    )


class AnomalyRunner:

    def __init__(
        self,
        raw_dir: Path | None = None,
        output_dir: Path | None = None,
        config_path: Path | None = None,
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
            / "anomalies.yaml"
        )

        with self.config_path.open(
            encoding="utf-8"
        ) as file:

            self.config = yaml.safe_load(file)

    def run(self) -> dict:

        run_id = uuid4().hex

        started = datetime.now(timezone.utc)

        store = AnomalyArtifactStore(
            self.output_dir,
            run_id,
        )

        manifest = {
            "run_id": run_id,
            "stage": "WS2",
            "status": "running",
            "started_at": started.isoformat(),

            "upstream_run_id": None,

            "ready_for_features": False,

            "configuration_fingerprint": (
                fingerprint_file(self.config_path)
            ),

            "summary": {},
            "blockers": [],
        }

        try:

            upstream = read_latest_manifest(
                self.output_dir
            )

            if upstream is None:

                manifest["status"] = (
                    "awaiting_upstream"
                )

                manifest["blockers"].append(
                    "Run WS1 cleaning first"
                )

            elif upstream["status"] not in {
                "completed_provisional",
                "completed",
            }:

                manifest["upstream_run_id"] = (
                    upstream["run_id"]
                )

                manifest["status"] = (
                    "awaiting_upstream"
                )

                manifest["blockers"].append(
                    "WS1 status: "
                    + upstream["status"]
                )

            elif (
                upstream["status"]
                == "completed_provisional"

                and not self.config.get(
                    "release", {}
                ).get(
                    "allow_provisional_ws1",
                    True,
                )
            ):

                manifest["status"] = (
                    "awaiting_upstream"
                )

                manifest["blockers"].append(
                    "Provisional WS1 outputs not permitted"
                )

            else:

                manifest["upstream_run_id"] = (
                    upstream["run_id"]
                )

                self.execute(
                    upstream,
                    store,
                    manifest,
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
        upstream: dict,
        store: AnomalyArtifactStore,
        manifest: dict,
    ) -> None:

        grid = read_verified_artifact(
            self.output_dir,
            upstream,
            "clean/grid_full.parquet",
        )

        master = read_verified_artifact(
            self.output_dir,
            upstream,
            "clean/sku_master_clean.parquet",
        )

        ledger = read_verified_artifact(
            self.output_dir,
            upstream,
            "reports/issue_ledger.parquet",
        )

        if grid.empty:

            raise ValueError(
                "Upstream demand grid is empty"
            )

        if "Product_Family" in master.columns:

            grid = grid.merge(
                master[
                    ["SKU_ID", "Product_Family"]
                ],

                on="SKU_ID",
                how="left",
                validate="many_to_one",
            )

        engine = AnomalyEngine(
            self.config
        )

        scored = engine.run(grid)

        cycle_evidence = (
            OrderingCycleDetector(
                **self.config.get(
                    "ordering_cycles", {}
                )
            ).detect(grid)
        )

        cycle_columns = [
            column
            for column in cycle_evidence.columns
            if column.startswith("cycle_")
        ]

        scored = scored.merge(
            cycle_evidence[
                KEYS + cycle_columns
            ],

            on=KEYS,
            how="left",
            validate="one_to_one",
        )

        contracts = self.config.get(
            "source_contracts", {}
        )

        # Business events
        events = load_verified_source(
            self.raw_dir,
            upstream,
            "events",
        )

        if events is None:

            events = pd.DataFrame(
                columns=sorted(
                    REQUIRED_EVENT_COLUMNS
                )
            )

            manifest["blockers"].append(
                "Business-event dataset unavailable"
            )

        elif not contracts.get(
            "events_confirmed", False
        ):

            events = pd.DataFrame(
                columns=sorted(
                    REQUIRED_EVENT_COLUMNS
                )
            )

            manifest["blockers"].append(
                "Event schema contract unverified"
            )

        else:

            events = map_columns(
                events,
                contracts["events_columns"],
                REQUIRED_EVENT_COLUMNS,
            )

        attributed = EventAttributor(
            **self.config.get("events", {})
        ).attribute(
            scored,
            events,
        )

        # Stockout accounting
        stockouts = load_verified_source(
            self.raw_dir,
            upstream,
            "stockouts",
        )

        if stockouts is None:

            stockouts = pd.DataFrame(
                columns=sorted(REQUIRED_COLUMNS)
            )

            manifest["blockers"].append(
                "Stockout dataset unavailable"
            )

        else:

            stockouts = map_columns(
                stockouts,
                contracts["stockouts_columns"],
                REQUIRED_COLUMNS,
            )

        stock_config = self.config.get(
            "stockouts", {}
        )

        accounting = StockoutEngine(
            absolute_tolerance=stock_config.get(
                "absolute_tolerance", 0.01
            ),

            relative_tolerance=stock_config.get(
                "relative_tolerance", 0.005
            ),
        ).analyze(stockouts)

        confirmed = (
            contracts.get(
                "stockouts_confirmed", False
            )

            and stock_config.get(
                "contracts_confirmed", False
            )
        )

        if not confirmed:

            manifest["blockers"].append(
                "Stockout accounting contract unverified"
            )

        reconstruction_config = self.config.get(
            "reconstruction", {}
        )

        reconstructed = DemandReconstructor(
            contracts_confirmed=confirmed,

            require_shipment_reconciliation=(
                stock_config.get(
                    "require_shipment_reconciliation",
                    True,
                )
            ),

            allow_missing_observed_shipments=(
                stock_config.get(
                    "allow_missing_observed_shipments",
                    False,
                )
            ),

            absolute_tolerance=stock_config.get(
                "absolute_tolerance", 0.01
            ),

            relative_tolerance=stock_config.get(
                "relative_tolerance", 0.005
            ),

            observed_confidence=(
                reconstruction_config.get(
                    "observed_confidence", 1.0
                )
            ),

            accounting_confidence=(
                reconstruction_config.get(
                    "accounting_confidence", 1.0
                )
            ),
        ).reconstruct(
            attributed,
            accounting,
        )

        resolved = AnomalyResolver(
            **self.config.get(
                "seasonal_resolution", {}
            )
        ).resolve(reconstructed)

        resolved = apply_cycle_evidence(
            resolved
        )

        quality = QualityAnomalyExtractor().extract(
            ledger
        )

        monthly_register = resolved.loc[
            resolved["final_anomaly_detected"]
        ].copy()

        monthly_register["grain"] = (
            "monthly_demand"
        )

        if len(resolved) != len(grid):

            raise AssertionError(
                "Demand-grid row accounting failed"
            )

        if resolved.duplicated(KEYS).any():

            raise AssertionError(
                "Duplicate reconstructed demand keys"
            )

        adjusted = resolved[
            "demand_is_adjusted"
        ].fillna(False)

        comparable = (
            resolved["Units_Observed"].notna()
            & resolved["Demand_Unconstrained"].notna()
        )

        unresolved = (
            resolved["Demand_Unconstrained"].isna()
            & resolved["row_status"].ne("structural")
        )

        summary = {
            "total_observations": len(resolved),

            "raw_statistical_flags": int(
                resolved["anomaly_detected"].sum()
            ),

            "monthly_anomalies": len(
                monthly_register
            ),

            "quality_issues": len(quality),

            "expected_patterns": int(
                resolved["final_resolution"]
                .eq("expected_pattern").sum()
            ),

            "event_candidates": int(
                resolved["final_anomaly"]
                .eq("A12").sum()
            ),

            "confirmed_stockouts": int(
                resolved["final_anomaly"]
                .eq("A13").sum()
            ),

            "adjusted_observations": int(
                adjusted.sum()
            ),

            "unknown_demand_observations": int(
                unresolved.sum()
            ),

            "observed_units_comparable": nullable_sum(
                resolved.loc[
                    comparable,
                    "Units_Observed",
                ]
            ),

            "reconstructed_units_comparable": (
                nullable_sum(
                    resolved.loc[
                        comparable,
                        "Demand_Unconstrained",
                    ]
                )
            ),

            "net_demand_adjustment": nullable_sum(
                resolved["Demand_Adjustment"]
            ),

            "by_anomaly": counts(
                monthly_register["final_anomaly"]
            ),

            "by_quality_anomaly": counts(
                quality["final_anomaly"]
            ),

            "by_resolution": counts(
                monthly_register["final_resolution"]
            ),

            "by_method": counts(
                resolved["demand_method"]
            ),
        }

        event_columns = [
            column
            for column in resolved.columns
            if column.startswith("event_")
            or column == "supported_event_ids"
        ]

        event_matches = resolved.loc[
            resolved["event_count"].gt(0),
            KEYS + event_columns,
        ]

        # Recheck input provenance before publishing.
        for metadata in upstream.get(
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
            manifest["configuration_fingerprint"],
        )

        outputs = {
            "clean/demand_unconstrained.parquet":
                resolved,

            "reports/anomaly_register.parquet":
                monthly_register,

            "reports/anomaly_evidence.parquet":
                resolved,

            "reports/quality_anomalies.parquet":
                quality,

            "reports/stockout_report.parquet":
                accounting,

            "reports/event_attribution.parquet":
                event_matches,
        }

        for name, frame in outputs.items():

            store.write_frame(
                name,
                frame,
            )

        store.write_json(
            "reports/reconstruction_summary.json",
            summary,
        )

        manifest["summary"] = summary

        if not upstream.get(
            "ready_for_forecasting", False
        ):

            manifest["blockers"].append(
                "WS1 release gates remain unresolved"
            )

        if not self.config.get(
            "release", {}
        ).get(
            "stockout_coverage_confirmed",
            False,
        ):

            manifest["blockers"].append(
                "Stockout source coverage not verified"
            )

        if unresolved.any():

            manifest["blockers"].append(
                f"{int(unresolved.sum())} "
                "non-structural observations "
                "have unknown reconstructed demand"
            )

        manifest["blockers"] = list(
            dict.fromkeys(manifest["blockers"])
        )

        # The original competition contracts
        # and historical availability are not
        # validated yet.
        manifest["ready_for_features"] = False

        manifest["status"] = (
            "completed_provisional"
        )


def main():

    parser = argparse.ArgumentParser(
        description="Celeris WS2 anomaly pipeline"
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

    parser.add_argument(
        "--config",
        type=Path,
        default=(
            settings.BASE_DIR
            / "config"
            / "anomalies.yaml"
        ),
    )

    args = parser.parse_args()

    report = AnomalyRunner(
        raw_dir=args.raw_dir,
        output_dir=args.output_dir,
        config_path=args.config,
    ).run()

    print(
        json.dumps(
            report,
            indent=2,
            ensure_ascii=False,
        )
    )

    if report["status"] == "failed":

        raise SystemExit(1)


if __name__ == "__main__":
    main()