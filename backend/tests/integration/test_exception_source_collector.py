
from copy import deepcopy
from uuid import uuid4

import pandas as pd
import pytest
import yaml

from app.pipeline.cleaning.artifacts import (
    ArtifactStore,
)

from app.pipeline.anomalies.artifacts import (
    AnomalyArtifactStore,
)

from app.pipeline.features.artifacts import (
    FeatureArtifactStore,
)

from app.pipeline.forecasting.reports import (
    BacktestArtifactStore,
)

from app.pipeline.forecasting.artifacts import (
    ForecastArtifactStore,
)

from app.pipeline.product_intelligence.artifacts import (
    ProductIntelligenceArtifactStore,
)

from app.pipeline.procurement.artifacts import (
    ProcurementArtifactStore,
)

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.ingestion.runner import (
    atomic_write_json,
)

from app.pipeline.exceptions.source_collector import (
    ExceptionSourceCollector,
)

from app.pipeline.exceptions.source_registry import (
    ExceptionSourceUnavailable,
    ExceptionSourceIntegrityError,
)


@pytest.fixture
def workspace(tmp_path):

    from app.core.config import settings

    root = tmp_path / "outputs"

    config_dir = tmp_path / "config"

    config_dir.mkdir()

    config = yaml.safe_load(

        (
            settings.BASE_DIR

            / "config"

            / "exceptions.yaml"

        ).read_text(
            encoding="utf-8"
        )
    )

    config_path = (
        config_dir / "exceptions.yaml"
    )

    config_path.write_text(

        yaml.safe_dump(config),

        encoding="utf-8",
    )

    names = [

        "pipeline",

        "cleaning",

        "labels",

        "anomalies",

        "features",

        "drivers",

        "forecasting",

        "product_intelligence",

        "procurement",
    ]

    hashes = {}

    for name in names:

        path = config_dir / f"{name}.yaml"

        path.write_text(

            f"name: {name}\n",

            encoding="utf-8",
        )

        hashes[name] = fingerprint_file(
            path
        )

    cleaning = ArtifactStore(
        root,
        "cleaning",
    )

    cleaning.write_parquet(

        "reports/issue_ledger.parquet",

        pd.DataFrame([{

            "issue_id":
                uuid4().hex,

            "rule_id": "R05",

            "filename": "train.csv",

            "row_reference": "42",

            "column": "Units_Sold",

            "issue_type":
                "invalid_numeric",

            "action": "review",

            "reason":
                "Invalid numeric observation",

            "confidence": 1.0,
        }]),
    )

    cleaning_manifest = cleaning.publish({

        "run_id": "cleaning",

        "status": "completed_provisional",

        "ready_for_forecasting": False,

        "configuration_fingerprints": {

            key: hashes[key]

            for key in (

                "pipeline",

                "cleaning",

                "labels",
            )
        },
    })

    anomalies = AnomalyArtifactStore(
        root,
        "anomalies",
    )

    anomalies.write_parquet(

        "reports/anomaly_register.parquet",

        pd.DataFrame([{

            "Date": "2026-10-01",

            "SKU_ID": "A",

            "Region": "India",

            "final_anomaly": "A1",

            "final_resolution": "review",

            "final_category": "demand_spike",

            "Units_Observed": 100.0,

            "Demand_Unconstrained": 100.0,

            "Demand_Adjustment": 0.0,
        }]),
    )

    anomaly_manifest = anomalies.publish({

        "run_id": "anomalies",

        "status": "completed_provisional",

        "upstream_run_id": "cleaning",

        "configuration_fingerprint":
            hashes["anomalies"],
    })

    feature_manifest = FeatureArtifactStore(

        root,

        "features",

    ).publish({

        "run_id": "features",

        "status": "completed_provisional",

        "upstream_run_id": "anomalies",

        "cleaning_run_id": "cleaning",

        "configuration_fingerprints": {

            "features":
                hashes["features"],

            "drivers":
                hashes["drivers"],
        },
    })

    backtest_manifest = BacktestArtifactStore(

        root,

        "backtesting",

    ).publish({

        "run_id": "backtesting",

        "status": "completed_provisional",

        "upstream_run_id": "features",

        "configuration_fingerprints": {

            "forecasting":
                hashes["forecasting"],

            "features":
                hashes["features"],
        },
    })

    forecasts = ForecastArtifactStore(

        root,

        "forecasting",
    )

    forecasts.write_frame(

        "forecasts/forecast_p10_p50_p90.parquet",

        pd.DataFrame([{

            "Origin": "2026-10-01",

            "Target_Date": "2026-11-01",

            "SKU_ID": "A",

            "Region": "India",

            "Horizon": 1,

            "Point_Forecast": None,

            "P10": 60.0,

            "P50": 100.0,

            "P90": 140.0,
        }]),
    )

    forecasts.write_frame(

        "forecasts/backtest_metrics.parquet",

        pd.DataFrame([{

            "Report_Level": "holdout",

            "Model": "selected_policy",

            "eligible_observations": 100,

            "scored_observations": 100,

            "coverage": 1.0,

            "wape": 35.0,

            "bias_pct": -20.0,
        }]),
    )

    forecast_manifest = forecasts.publish({

        "run_id": "forecasting",

        "status": "completed_provisional",

        "ready_for_production": False,

        "configuration_fingerprints": {

            "forecasting":
                hashes["forecasting"],

            "features":
                hashes["features"],
        },

        "upstream_runs": {

            "cleaning": "cleaning",

            "anomalies": "anomalies",

            "features": "features",

            "backtesting": "backtesting",
        },
    })

    product_id = uuid4().hex

    products = ProductIntelligenceArtifactStore(

        root / "product_intelligence",

        product_id,
    )

    products.write_frame(

        "lifecycle/review_queue.parquet",

        pd.DataFrame([{

            "SKU_ID": "A",

            "Region": "India",

            "signal": "approaching_eol",

            "priority": "high",

            "recommended_review":
                "Inspect EOL metadata",

            "automatic_action": False,

        }, {

            "SKU_ID": "A",

            "Region": "India",

            "signal": "historical_stockout",

            "priority": "medium",

            "recommended_review":
                "Review historical stockout",

            "automatic_action": False,
        }]),
    )

    products.write_frame(

        "stockouts/review.parquet",

        pd.DataFrame([{

            "Date": "2026-10-01",

            "SKU_ID": "A",

            "Region": "India",

            "stockout_category":
                "confirmed_stockout",

            "confirmed_stockout": True,

            "stockout_accounting_status":
                "valid",

            "Units_Observed": 100.0,

            "Demand_Unconstrained": 160.0,

            "Demand_Adjustment": 60.0,

            "stockout_lost_sales": 30.0,

            "stockout_backordered": 40.0,

            "stockout_carried_in": 10.0,

            "requested_demand": 160.0,

            "demand_method":
                "stockout_accounting",
        }]),
    )

    product_manifest = products.publish({

        "run_id": product_id,

        "status": "completed_provisional",

        "as_of": "2026-10-01",

        "provenance": {

            "cleaning_run_id": "cleaning",

            "demand_run_id": "anomalies",

            "provisional": True,
        },

        "forecast_status": {

            "available": False,
        },

        "configuration_fingerprint":
            hashes["product_intelligence"],

    }, latest_root=root)

    plan_id = uuid4().hex

    procurement = ProcurementArtifactStore(

        root / "procurement",

        plan_id,
    )

    procurement.write_parquet(

        "recommendations.parquet",

        pd.DataFrame([{

            "sku": "A",

            "region": "India",

            "as_of": "2026-11-21",

            "backorders": 100,

            "forecast_coverage": 1.0,

            "inventory_position": 1500,

            "raw_order_quantity": 3800,

            "recommended_units": 3800,

            "unfulfilled_units": 0,

            "estimated_cost": 190000.0,

            "currency": "INR",

            "order_status": "recommended",

            "risk_status": "existing_backorders",

            "physical_stock_gap": 1900.0,

            "excess_inventory_position": 0,
        }]),
    )

    procurement_manifest = procurement.publish({

        "plan_id": plan_id,

        "status": "completed",

        "planning_date": "2026-11-21",

        "source": {

            "kind": "baseline",

            "baseline_run_id": "forecasting",
        },

        "configuration_fingerprint":
            hashes["procurement"],

        "automatic_purchase_order": False,

        "production_ready": False,
    })

    collector = ExceptionSourceCollector(

        root=root,

        config_path=config_path,

        config_dir=config_dir,
    )

    return {

        "root": root,

        "config_dir": config_dir,

        "config_path": config_path,

        "config": config,

        "collector": collector,

        "plan_id": plan_id,

        "cleaning": cleaning_manifest,

        "anomalies": anomaly_manifest,

        "features": feature_manifest,

        "backtesting": backtest_manifest,

        "forecasting": forecast_manifest,

        "product": product_manifest,

        "procurement": procurement_manifest,
    }


def collect(workspace, **changes):

    arguments = {

        "allow_provisional": True,

        "procurement_plan_id":
            workspace["plan_id"],

        **changes,
    }

    return workspace["collector"].collect(
        **arguments
    )


def coverage(result, source):

    return next(

        item

        for item in result["source_coverage"]

        if item["source"] == source
    )


def update_config(workspace):

    workspace["config_path"].write_text(

        yaml.safe_dump(
            workspace["config"]
        ),

        encoding="utf-8",
    )


def test_all_six_sources_collected(workspace):

    result = collect(workspace)

    assert result["summary"][
        "collected_sources"
    ] == 6

    assert len(
        result["source_inventory"]
    ) == 7

    assert result["summary"][
        "unique_exceptions"
    ] == 10

    assert result["summary"][
        "complete_source_availability"
    ]

    assert not result["summary"][
        "source_coverage_verified"
    ]


def test_no_procurement_plan_selected(
    workspace,
):

    result = collect(

        workspace,

        procurement_plan_id=None,
    )

    assert coverage(

        result,

        "procurement",

    )["status"] == "not_selected"

    assert result["summary"][
        "collected_sources"
    ] == 5

    assert result["summary"][
        "unique_exceptions"
    ] == 7

    assert not result["summary"][
        "complete_source_availability"
    ]


def test_provisional_sources_require_authorization(
    workspace,
):

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        collect(

            workspace,

            allow_provisional=False,
        )


def test_disabled_source(workspace):

    workspace["config"]["sources"][
        "data_quality"
    ]["enabled"] = False

    update_config(workspace)

    result = collect(workspace)

    assert coverage(

        result,

        "data_quality",

    )["status"] == "disabled"

    assert result["summary"][
        "unique_exceptions"
    ] == 9


def test_partial_availability_prohibited(
    workspace,
):

    workspace["config"][
        "source_verification"
    ][
        "allow_partial_source_availability"
    ] = False

    update_config(workspace)

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        collect(

            workspace,

            procurement_plan_id=None,
        )


def test_corrupt_artifact_blocks_collection(
    workspace,
):

    metadata = workspace["cleaning"][
        "artifacts"
    ][
        "reports/issue_ledger.parquet"
    ]

    path = (
        workspace["root"]
        / metadata["path"]
    )

    with path.open("ab") as file:

        file.write(b"corrupted")

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        collect(workspace)


def test_configuration_change_blocks_collection(
    workspace,
):

    path = (
        workspace["config_dir"]
        / "cleaning.yaml"
    )

    path.write_text(

        "changed: true\n",

        encoding="utf-8",
    )

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        collect(workspace)


def test_stale_forecast_excluded(workspace):

    manifest = deepcopy(
        workspace["forecasting"]
    )

    manifest["upstream_runs"][
        "features"
    ] = "older_features"

    atomic_write_json(

        workspace["root"]

        / "reports"

        / "forecast_manifest.json",

        manifest,
    )

    result = collect(workspace)

    assert coverage(

        result,

        "forecast",

    )["status"] == "unavailable"

    assert coverage(

        result,

        "procurement",

    )["status"] == "unavailable"

    assert result["summary"][
        "collected_sources"
    ] == 4


def test_stale_product_report_excluded(
    workspace,
):

    manifest = deepcopy(
        workspace["product"]
    )

    manifest["provenance"][
        "demand_run_id"
    ] = "older_demand"

    atomic_write_json(

        workspace["root"]

        / "reports"

        / "product_intelligence_manifest.json",

        manifest,
    )

    result = collect(workspace)

    assert coverage(

        result,

        "lifecycle",

    )["status"] == "unavailable"

    assert coverage(

        result,

        "stockout",

    )["status"] == "unavailable"

    assert any(

        "A13" in item["reason"]

        for item in result["coverage_gaps"]
    )


def test_excluded_stockout_ownership_reported(
    workspace,
):

    workspace["config"]["sources"][
        "stockout"
    ]["enabled"] = False

    update_config(workspace)

    result = collect(workspace)

    assert any(

        "excluded lifecycle historical_stockout"
        in item["reason"]

        for item in result["coverage_gaps"]
    )


def test_global_signal_limit(workspace):

    workspace["config"]["limits"][
        "maximum_input_signals"
    ] = 1

    update_config(workspace)

    with pytest.raises(

        ValueError,

        match="Global exception signal",
    ):

        collect(workspace)


def test_invalid_procurement_plan_id(workspace):

    with pytest.raises(ValueError):

        collect(

            workspace,

            procurement_plan_id="../invalid",
        )


def test_missing_procurement_plan(workspace):

    result = collect(

        workspace,

        procurement_plan_id=uuid4().hex,
    )

    item = coverage(
        result,
        "procurement",
    )

    assert item["status"] == "unavailable"

    assert item["emitted_signals"] is None


def test_manifest_changed_during_collection(
    workspace,
    monkeypatch,
):

    collector = workspace["collector"]

    original = collector.load_snapshot

    calls = 0

    def changed_snapshot(plan_id=None):

        nonlocal calls

        calls += 1

        result = original(plan_id)

        if calls > 1:

            result["upstream"][
                "cleaning"
            ]["changed"] = True

        return result

    monkeypatch.setattr(

        collector,

        "load_snapshot",

        changed_snapshot,
    )

    with pytest.raises(
        ExceptionSourceIntegrityError
    ):

        collect(workspace)


def test_source_artifact_ownership(
    workspace,
):

    manifest = deepcopy(
        workspace["cleaning"]
    )

    manifest["artifacts"][
        "reports/issue_ledger.parquet"
    ]["path"] = (

        "runs/other_run/"

        "reports/issue_ledger.parquet"
    )

    atomic_write_json(

        workspace["root"]

        / "reports"

        / "cleaning_manifest.json",

        manifest,
    )

    with pytest.raises(

        ExceptionSourceIntegrityError,

        match="different analytical run",
    ):

        collect(workspace)


def test_complete_exception_collector_smoke(
    workspace,
):

    result = collect(workspace)

    summary = result["summary"]

    assert summary["unique_exceptions"] == 10

    assert summary["exception_groups"] == 4

    assert summary["source_counts"] == {

        "data_quality": 1,

        "demand_anomaly": 1,

        "forecast": 3,

        "procurement": 3,

        "lifecycle": 1,

        "stockout": 1,
    }

    assert summary["priority_counts"] == {

        "high": 3,

        "medium": 5,

        "review": 2,
    }

    assert not result["production_ready"]

    assert not result["automatic_actions"]

    print("\nUNIFIED EXCEPTION SUMMARY")

    print(summary)

    print("\nSOURCE COVERAGE")

    print(

        pd.DataFrame(

            result["source_coverage"]

        ).to_string(index=False)
    )

    print("\nVERIFIED SOURCE INVENTORY")

    print(

        pd.DataFrame(

            result["source_inventory"]

        ).to_string(index=False)
    )

    print("\nCONFIGURATION INVENTORY")

    print(result["configuration_inventory"])

    print("\nCOVERAGE GAPS")

    print(result["coverage_gaps"])

    print("\nNORMALIZED EXCEPTIONS")

    for item in result["exceptions"]:

        print({

            "source": item["source"],

            "signal": item["signal"],

            "priority": item["priority"],

            "scope": item["scope"],
        })

    print("\nCOMPLETE EXCEPTION COLLECTION PASSED")
