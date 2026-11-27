
from pathlib import Path

import pandas as pd
import pytest
import yaml

from app.pipeline.cleaning.artifacts import (
    ArtifactStore,
)

from app.pipeline.anomalies.artifacts import (
    AnomalyArtifactStore,
)

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.pipeline.product_intelligence.product_source import (
    ProductSourceAdapter,
    ProductSourceUnavailable,
)

from app.pipeline.product_intelligence.engine import (
    ProductIntelligenceEngine,
)


@pytest.fixture
def workspace(tmp_path, request):

    confirmed_lifecycle = getattr(request, "param", False)

    root = tmp_path / "outputs"

    config_dir = tmp_path / "config"

    config_dir.mkdir()

    pipeline_path = (
        config_dir / "pipeline.yaml"
    )

    anomalies_path = (
        config_dir / "anomalies.yaml"
    )

    features_path = (
        config_dir / "features.yaml"
    )

    pipeline_path.write_text(

        yaml.safe_dump({

            "contracts_confirmed":
                confirmed_lifecycle,
        }),

        encoding="utf-8",
    )

    anomalies_path.write_text(

        yaml.safe_dump({

            "source_contracts": {

                "stockouts_confirmed":
                    False,
            },

            "stockouts": {

                "contracts_confirmed":
                    False,
            },

            "release": {

                "stockout_coverage_confirmed":
                    False,
            },
        }),

        encoding="utf-8",
    )

    features_path.write_text(

        yaml.safe_dump({

            "lifecycle": {

                "master_availability_confirmed":
                    confirmed_lifecycle,
            },

            "release": {

                "historical_availability_confirmed":
                    confirmed_lifecycle,
            },
        }),

        encoding="utf-8",
    )

    master = pd.DataFrame({

        "SKU_ID": ["A"],

        "Product_Family": ["Brakes"],

        "Launch_Date": ["2020-01-01"],

        "EOL_Date": ["2027-01-01"],

        "Predecessor_SKU": [None],
    })

    unresolved = pd.DataFrame({

        "SKU_ID": pd.Series(
            dtype="string"
        ),

        "_lifecycle_status": pd.Series(
            dtype="string"
        ),
    })

    cleaning_store = ArtifactStore(

        root,

        "cleaning",
    )

    cleaning_store.write_parquet(

        "clean/sku_master_clean.parquet",

        master,
    )

    cleaning_store.write_parquet(

        "clean/unresolved_records.parquet",

        unresolved,
    )

    cleaning = cleaning_store.publish({

        "run_id": "cleaning",

        "stage": "WS1",

        "status": "completed_provisional",

        "ready_for_forecasting": False,

        "configuration_fingerprints": {

            "pipeline":
                fingerprint_file(
                    pipeline_path
                ),
        },

        "source_fingerprints": {},

        "blockers": [],
    })

    history = pd.DataFrame({

        "Date": pd.date_range(

            "2025-01-01",

            periods=22,

            freq="MS",
        ),

        "SKU_ID": "A",

        "Region": "India",

        "Units_Observed": 100.0,

        "Demand_Unconstrained": 100.0,

        "Demand_Adjustment": 0.0,

        "demand_method": "observed_proxy",

        "row_status": "observed",

        "stockout_accounting_status": None,

        "stockout_detected": None,

        "stockout_shipped": None,

        "stockout_backordered": None,

        "stockout_lost_sales": None,

        "stockout_carried_in": None,

        "requested_demand": None,

        "final_anomaly": "none",
    })

    accounting = pd.DataFrame({

        "Date":
            pd.Series(
                dtype="datetime64[ns]"
            ),

        "SKU_ID":
            pd.Series(
                dtype="string"
            ),

        "Region":
            pd.Series(
                dtype="string"
            ),
    })

    anomaly_store = AnomalyArtifactStore(

        root,

        "anomalies",
    )

    anomaly_store.write_frame(

        "clean/demand_unconstrained.parquet",

        history,
    )

    anomaly_store.write_frame(

        "reports/stockout_report.parquet",

        accounting,
    )

    anomalies = anomaly_store.publish({

        "run_id": "anomalies",

        "stage": "WS2",

        "status": "completed_provisional",

        "ready_for_features": False,

        "upstream_run_id": "cleaning",

        "configuration_fingerprint":
            fingerprint_file(
                anomalies_path
            ),

        "blockers": [],
    })

    adapter = ProductSourceAdapter(

        root=root,

        pipeline_path=pipeline_path,

        anomalies_path=anomalies_path,

        features_path=features_path,
    )

    return {

        "root": root,

        "adapter": adapter,

        "cleaning": cleaning,

        "anomalies": anomalies,

        "pipeline_path": pipeline_path,

        "anomalies_path": anomalies_path,

        "features_path": features_path,

        "anomaly_store": anomaly_store,
    }


def test_verified_source_loading(workspace):

    context = workspace["adapter"].load(

        allow_provisional=True,
    )

    assert len(context["master"]) == 1

    assert len(context["history"]) == 22

    assert context["as_of"] == (
        pd.Timestamp("2026-10-01")
    )

    assert context["provenance"][
        "demand_run_id"
    ] == "anomalies"


def test_explicit_provisional_authorization(
    workspace,
):

    with pytest.raises(

        ProductSourceUnavailable,

        match="provisional authorization",
    ):

        workspace["adapter"].load()


def test_unconfirmed_contracts_preserved(
    workspace,
):

    context = workspace["adapter"].load(

        allow_provisional=True,
    )

    config = context["configuration"]

    assert not config[
        "master_contracts_confirmed"
    ]

    assert not config[
        "stockout_contracts_confirmed"
    ]

    assert not config[
        "stockout_coverage_confirmed"
    ]


def test_optional_forecast_absence(workspace):

    adapter = workspace["adapter"]

    context = adapter.load(

        allow_provisional=True,
    )

    forecast = adapter.forecast_context(
        context
    )

    assert not forecast["available"]


def test_stale_run(workspace):

    with pytest.raises(

        ProductSourceUnavailable,

        match="Demand run changed",
    ):

        workspace["adapter"].load(

            run_id="older",

            allow_provisional=True,
        )


def test_configuration_tampering(workspace):

    path = workspace["pipeline_path"]

    path.write_text(

        "contracts_confirmed: true\n",

        encoding="utf-8",
    )

    with pytest.raises(
        (ValueError, RuntimeError)
    ):

        workspace["adapter"].load(

            allow_provisional=True,
        )


def test_artifact_tampering(workspace):

    metadata = workspace["anomalies"][
        "artifacts"
    ][
        "clean/demand_unconstrained.parquet"
    ]

    path = workspace["root"] / metadata[
        "path"
    ]

    with path.open("ab") as file:

        file.write(b"tampered")

    with pytest.raises(
        (ValueError, RuntimeError)
    ):

        workspace["adapter"].load(

            allow_provisional=True,
        )


def test_source_lineage_rejection(workspace):

    manifest = {

        **workspace["anomalies"],

        "upstream_run_id":
            "incorrect_cleaning",
    }

    workspace["anomaly_store"].publish(
        manifest
    )

    with pytest.raises(

        ProductSourceUnavailable,

        match="lineage mismatch",
    ):

        workspace["adapter"].load(

            allow_provisional=True,
        )


def test_source_revalidation(workspace):

    adapter = workspace["adapter"]

    context = adapter.load(

        allow_provisional=True,
    )

    assert adapter.revalidate(
        context
    )


def test_revalidation_detects_changes(workspace):

    adapter = workspace["adapter"]

    context = adapter.load(

        allow_provisional=True,
    )

    metadata = workspace["anomalies"][
        "artifacts"
    ][
        "reports/stockout_report.parquet"
    ]

    path = workspace["root"] / metadata[
        "path"
    ]

    with path.open("ab") as file:

        file.write(b"tampered")

    with pytest.raises(
        (ValueError, RuntimeError)
    ):

        adapter.revalidate(context)


def test_missing_workspace(tmp_path):

    adapter = ProductSourceAdapter(

        root=tmp_path / "empty"
    )

    with pytest.raises(

        ProductSourceUnavailable,

        match="Complete WS1 and WS2",
    ):

        adapter.load(

            allow_provisional=True
        )


def test_artifact_row_limit(workspace):

    adapter = workspace["adapter"]

    adapter.config = {

        "limits": {

            "maximum_history_rows": 10,
        },
    }

    with pytest.raises(

        ValueError,

        match="row limit",
    ):

        adapter.load(

            allow_provisional=True,
        )


def test_artifact_to_engine_integration(
    workspace,
):

    adapter = workspace["adapter"]

    context = adapter.load(

        allow_provisional=True,
    )

    result = ProductIntelligenceEngine().run(

        master=context["master"],

        history=context["history"],

        as_of=context["as_of"],

        unresolved=context["unresolved"],

        master_contracts_confirmed=

            context["configuration"][
                "master_contracts_confirmed"
            ],
    )

    assert result["summary"][
        "master_products"
    ] == 1

    assert result["summary"][
        "verified_master_products"
    ] == 0

    assert result["summary"][
        "represented_series"
    ] == 1

    assert adapter.revalidate(
        context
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

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
)

from app.services.product_intelligence_service import (
    ProductIntelligenceService,
)

from app.pipeline.product_intelligence.artifacts import (
    read_product_manifest,
)

from fastapi import FastAPI

from fastapi.testclient import TestClient

from app.api.v1.routes import (
    lifecycle,
    stockouts,
)


@pytest.fixture
def enriched_workspace(workspace):

    root = workspace["root"]

    inference = pd.DataFrame({

        "Origin":
            pd.Timestamp("2026-10-01"),

        "Target_Date":
            pd.date_range(

                "2026-11-01",

                periods=6,

                freq="MS",
            ),

        "SKU_ID": "A",

        "Region": "India",

        "Horizon": list(range(1, 7)),

        "rolling_12_count": 12,

        "Predecessor_SKU": pd.NA,
    })

    features = FeatureArtifactStore(

        root,

        "features",
    )

    features.write_parquet(

        "features/inference_features.parquet",

        inference,
    )

    features.publish({

        "run_id": "features",

        "status": "completed_provisional",

        "upstream_run_id": "anomalies",

        "cleaning_run_id": "cleaning",

        "ready_for_training": False,

        "configuration_fingerprints": {

            "features": fingerprint_file(
                workspace["features_path"]
            ),
        },
    })

    BacktestArtifactStore(

        root,

        "backtesting",

    ).publish({

        "run_id": "backtesting",

        "status": "completed_provisional",

        "upstream_run_id": "features",

        "ready_for_production": False,
    })

    forecasts = inference[
        FORECAST_KEYS
    ].copy()

    forecasts["Point_Forecast"] = [

        100.0,
        80.0,
        60.0,
        40.0,
        20.0,
        10.0,
    ]

    forecasts["Selected_Model"] = (
        "seasonal_naive"
    )

    forecasts["Product_Family"] = "Brakes"

    forecasts["P10"] = (
        forecasts["Point_Forecast"] * 0.8
    )

    forecasts["P50"] = (
        forecasts["Point_Forecast"]
    )

    forecasts["P90"] = (
        forecasts["Point_Forecast"] * 1.2
    )

    candidates = forecasts[
        FORECAST_KEYS
    ].copy()

    candidates["Model"] = "coldstart"

    candidates["Prediction"] = float("nan")

    candidates["Method"] = "unavailable"

    store = ForecastArtifactStore(

        root,

        "forecasting",
    )

    store.write_frame(

        "forecasts/forecast_p10_p50_p90.parquet",

        forecasts,
    )

    store.write_frame(

        "forecasts/forecast_candidates.parquet",

        candidates,
    )

    manifest = store.publish({

        "run_id": "forecasting",

        "status": "completed_provisional",

        "ready_for_production": False,

        "upstream_runs": {

            "cleaning": "cleaning",

            "anomalies": "anomalies",

            "features": "features",

            "backtesting": "backtesting",
        },
    })

    return {

        **workspace,

        "forecast_manifest": manifest,

        "forecasts": forecasts,

        "inference": inference,
    }


@pytest.fixture
def product_service(workspace):

    return ProductIntelligenceService(

        root=workspace["root"],

        source_adapter=workspace["adapter"],
    )

def test_successful_forecast_context(
    enriched_workspace,
):

    adapter = enriched_workspace[
        "adapter"
    ]

    source = adapter.load(
        allow_provisional=True
    )

    result = adapter.forecast_context(
        source
    )

    assert result["available"]

    assert len(result["forecasts"]) == 6

    assert len(result["inference"]) == 6

    assert len(result["candidates"]) == 6

    assert result["provisional"]


def test_complete_forecast_revalidation(
    enriched_workspace,
):

    adapter = enriched_workspace[
        "adapter"
    ]

    source = adapter.load(
        allow_provisional=True
    )

    adapter.forecast_context(source)

    assert adapter.revalidate(

        source,

        include_forecast=True,
    )


def test_forecast_artifact_tampering(
    enriched_workspace,
):

    adapter = enriched_workspace[
        "adapter"
    ]

    source = adapter.load(
        allow_provisional=True
    )

    metadata = enriched_workspace[
        "forecast_manifest"
    ]["artifacts"][
        "forecasts/forecast_candidates.parquet"
    ]

    path = enriched_workspace[
        "root"
    ] / metadata["path"]

    with path.open("ab") as file:

        file.write(b"tampered")

    with pytest.raises(
        (ValueError, RuntimeError)
    ):

        adapter.forecast_context(
            source
        )


def test_forecast_revalidation_tampering(
    enriched_workspace,
):

    adapter = enriched_workspace[
        "adapter"
    ]

    source = adapter.load(
        allow_provisional=True
    )

    adapter.forecast_context(source)

    metadata = enriched_workspace[
        "forecast_manifest"
    ]["artifacts"][
        "forecasts/forecast_p10_p50_p90.parquet"
    ]

    path = enriched_workspace[
        "root"
    ] / metadata["path"]

    with path.open("ab") as file:

        file.write(b"tampered")

    with pytest.raises(
        (ValueError, RuntimeError)
    ):

        adapter.revalidate(

            source,

            include_forecast=True,
        )


def test_forecast_lineage_rejected(
    enriched_workspace,
):

    root = enriched_workspace["root"]

    store = ForecastArtifactStore(

        root,

        "incorrect_forecast",
    )

    store.publish({

        "run_id": "incorrect_forecast",

        "status": "completed_provisional",

        "upstream_runs": {

            "cleaning": "wrong_cleaning",

            "anomalies": "anomalies",

            "features": "features",

            "backtesting": "backtesting",
        },
    })

    adapter = enriched_workspace[
        "adapter"
    ]

    source = adapter.load(
        allow_provisional=True
    )

    result = adapter.forecast_context(
        source
    )

    assert not result["available"]

def test_historical_report_generation(
    product_service,
):

    result = product_service.run(

        allow_provisional=True,

        include_forecast=False,
    )

    assert result["status"] == (
        "completed_provisional"
    )

    assert result["summary"]["lifecycle"][
        "master_products"
    ] == 1

    assert not result["forecast_status"][
        "available"
    ]

    assert not result["production_ready"]


def test_latest_report_persistence(
    product_service,
):

    result = product_service.run(
        allow_provisional=True
    )

    latest = read_product_manifest(
        product_service.root
    )

    restored = read_product_manifest(

        product_service.root,

        result["run_id"],
    )

    assert latest == result

    assert restored == result


def test_complete_enriched_report(
    enriched_workspace,
):

    service = ProductIntelligenceService(

        root=enriched_workspace["root"],

        source_adapter=enriched_workspace["adapter"],
    )

    result = service.run(
        allow_provisional=True
    )

    assert result["forecast_status"][
        "available"
    ]

    exposure = result[
        "summary"
    ]["forecast_exposure"]

    assert exposure[
        "complete_forecast_units"
    ] == 310

    assert exposure[
        "verified_lifecycle_series"
    ] == 0

    assert exposure[
        "complete_post_eol_units"
    ] is None

    cold = result[
        "summary"
    ]["coldstart_evidence"]

    assert cold[
        "coldstart_status_counts"
    ]["sufficient_history"] == 1

    assert not cold[
        "confidence_calibrated"
    ]


def test_report_pagination(
    product_service,
):

    result = product_service.run(
        allow_provisional=True
    )

    first = product_service.records(

        "stockout_records",

        run_id=result["run_id"],

        limit=5,
    )

    second = product_service.records(

        "stockout_records",

        run_id=result["run_id"],

        limit=5,

        offset=5,
    )

    assert first["total"] == 22

    assert len(first["items"]) == 5

    assert first["items"] != second["items"]


def test_report_filtering(
    product_service,
):

    product_service.run(
        allow_provisional=True
    )

    matched = product_service.records(

        "portfolio",

        SKU_ID="A",

        Region="India",
    )

    absent = product_service.records(

        "portfolio",

        SKU_ID="UNKNOWN",
    )

    assert matched["total"] == 1

    assert absent["total"] == 0


def test_query_filter_parameterized(
    product_service,
):

    product_service.run(
        allow_provisional=True
    )

    result = product_service.records(

        "portfolio",

        SKU_ID="' OR 1=1 --",
    )

    assert result["total"] == 0


def test_invalid_report_filter(
    product_service,
):

    product_service.run(
        allow_provisional=True
    )

    with pytest.raises(ValueError):

        product_service.records(

            "products",

            Region="India",
        )


def test_missing_optional_report(
    product_service,
):

    product_service.run(

        allow_provisional=True,

        include_forecast=False,
    )

    with pytest.raises(FileNotFoundError):

        product_service.records(
            "exposure"
        )


def test_report_tampering_detected(
    product_service,
):

    result = product_service.run(
        allow_provisional=True
    )

    metadata = result["artifacts"][
        "lifecycle/portfolio.parquet"
    ]

    path = (

        product_service.report_root

        / metadata["path"]
    )

    with path.open("ab") as file:

        file.write(b"tampered")

    with pytest.raises(
        (ValueError, RuntimeError)
    ):

        product_service.records(
            "portfolio"
        )


def test_stale_report_rejected(
    product_service,
    workspace,
):

    product_service.run(
        allow_provisional=True
    )

    AnomalyArtifactStore(

        workspace["root"],

        "new_anomaly_run",

    ).publish({

        "run_id": "new_anomaly_run",

        "status": "completed_provisional",

        "upstream_run_id": "cleaning",
    })

    with pytest.raises(

        ProductSourceUnavailable,

        match="stale",
    ):

        product_service.summary()


def test_historical_report_retrieval(
    product_service,
    workspace,
):

    result = product_service.run(
        allow_provisional=True
    )

    AnomalyArtifactStore(

        workspace["root"],

        "new_anomaly_run",

    ).publish({

        "run_id": "new_anomaly_run",

        "status": "completed_provisional",

        "upstream_run_id": "cleaning",
    })

    restored = product_service.summary(

        run_id=result["run_id"],

        allow_stale=True,
    )

    assert not restored["lineage"][
        "current"
    ]

    assert "anomalies" in restored[
        "lineage"
    ]["changed_stages"]


def test_product_dimensions(
    product_service,
):

    product_service.run(
        allow_provisional=True
    )

    result = product_service.dimensions()

    assert result["skus"] == ["A"]

    assert result["regions"] == ["India"]


def test_invalid_saved_report_id(
    product_service,
):

    with pytest.raises(ValueError):

        product_service.latest(
            "../invalid"
        )


def test_invalid_report_name(
    product_service,
):

    with pytest.raises(ValueError):

        product_service.records(
            "../private"
        )


def test_concurrent_product_analysis(
    product_service,
):

    product_service.lock.acquire()

    try:

        with pytest.raises(RuntimeError):

            product_service.run(
                allow_provisional=True
            )

    finally:

        product_service.lock.release()


def test_run_lock_released_on_error(
    product_service,
):

    with pytest.raises(
        ProductSourceUnavailable
    ):

        product_service.run(
            allow_provisional=False
        )

    assert product_service.lock.acquire(
        blocking=False
    )

    product_service.lock.release()

@pytest.fixture
def product_client(
    product_service,
    monkeypatch,
):

    monkeypatch.setattr(

        lifecycle,

        "product_intelligence_service",

        product_service,
    )

    monkeypatch.setattr(

        stockouts,

        "product_intelligence_service",

        product_service,
    )

    app = FastAPI()

    app.include_router(

        lifecycle.router,

        prefix="/api/v1",
    )

    app.include_router(

        stockouts.router,

        prefix="/api/v1",
    )

    return TestClient(app)


def test_api_product_status(
    product_client,
):

    response = product_client.get(
        "/api/v1/lifecycle/status"
    )

    assert response.status_code == 200

    assert response.json()[
        "historical_available"
    ]

    assert not response.json()[
        "source_artifacts_validated"
    ]


def test_api_product_missing_report(
    product_client,
):

    response = product_client.get(
        "/api/v1/lifecycle/summary"
    )

    assert response.status_code == 404


def test_api_product_provisional_gate(
    product_client,
):

    response = product_client.post(

        "/api/v1/lifecycle/run",

        json={

            "allow_provisional": False,
        },
    )

    assert response.status_code == 409


def test_api_product_invalid_pagination(
    product_client,
):

    response = product_client.get(

        "/api/v1/lifecycle/portfolio",

        params={"limit": 501},
    )

    assert response.status_code == 422


def test_shared_lifecycle_stockout_api(
    product_client,
):

    response = product_client.post(

        "/api/v1/lifecycle/run",

        json={

            "allow_provisional": True,

            "include_forecast": False,
        },
    )

    assert response.status_code == 200, (
        response.text
    )

    manifest = response.json()

    identifier = manifest[
        "run_id"
    ]

    for endpoint in [

        "/lifecycle/manifest",

        "/lifecycle/summary",

        "/lifecycle/dimensions",

        "/lifecycle/products",

        "/lifecycle/portfolio",

        "/lifecycle/transitions",

        "/lifecycle/review",

        "/stockouts/summary",

        "/stockouts/monthly",

        "/stockouts/series",

        "/stockouts/records",

        "/stockouts/review",
    ]:

        result = product_client.get(

            "/api/v1" + endpoint,

            params={"run_id": identifier},
        )

        assert result.status_code == 200, (

            endpoint,

            result.text,
        )

        assert result.json()[
            "run_id"
        ] == identifier

    print(
        "\nSHARED LIFECYCLE AND STOCKOUT API PASSED"
    )


def test_api_stockout_execution(
    product_client,
):

    response = product_client.post(

        "/api/v1/stockouts/run",

        json={

            "allow_provisional": True,

            "include_forecast": False,
        },
    )

    assert response.status_code == 200

    result = response.json()

    summary = product_client.get(
        "/api/v1/stockouts/summary"
    )

    assert summary.status_code == 200

    assert summary.json()["run_id"] == (
        result["run_id"]
    )


def test_enriched_product_api_smoke(
    enriched_workspace,
    monkeypatch,
):

    service = ProductIntelligenceService(

        root=enriched_workspace["root"],

        source_adapter=enriched_workspace["adapter"],
    )

    monkeypatch.setattr(

        lifecycle,

        "product_intelligence_service",

        service,
    )

    monkeypatch.setattr(

        stockouts,

        "product_intelligence_service",

        service,
    )

    app = FastAPI()

    app.include_router(

        lifecycle.router,

        prefix="/api/v1",
    )

    app.include_router(

        stockouts.router,

        prefix="/api/v1",
    )

    client = TestClient(app)

    response = client.post(

        "/api/v1/lifecycle/run",

        json={

            "allow_provisional": True,

            "include_forecast": True,
        },
    )

    assert response.status_code == 200, (
        response.text
    )

    manifest = response.json()

    assert manifest["forecast_status"][
        "available"
    ]

    exposure = client.get(
        "/api/v1/lifecycle/exposure"
    )

    coldstart = client.get(
        "/api/v1/lifecycle/coldstart"
    )

    assert exposure.status_code == 200

    assert coldstart.status_code == 200

    print("\nPRODUCT INTELLIGENCE SUMMARY")

    print(manifest["summary"])

    print("\nFORECAST EXPOSURE")

    print(

        pd.DataFrame(

            exposure.json()["items"]

        ).to_string(index=False)
    )

    print("\nCOLDSTART EVIDENCE")

    print(

        pd.DataFrame(

            coldstart.json()["items"]

        ).to_string(index=False)
    )

    print(
        "\nCOMPLETE PRODUCT INTELLIGENCE API SMOKE TEST PASSED"
    )

@pytest.mark.parametrize("workspace", [True], indirect=True)
def test_confirmed_lifecycle_enriched_report(
    enriched_workspace,
):

    workspace = enriched_workspace
    root = workspace["root"]

    adapter = workspace["adapter"]

    service = ProductIntelligenceService(
        root=root,
        source_adapter=adapter,
    )

    report = service.run(
        allow_provisional=True,
        include_forecast=True,
    )

    assert report["forecast_status"]["available"]

    summary = report["summary"]

    assert summary["lifecycle"][
        "verified_master_products"
    ] == 1

    assert summary["forecast_exposure"][
        "complete_forecast_units"
    ] == 310

    assert summary["forecast_exposure"][
        "complete_post_eol_units"
    ] == 70

    exposure = service.records("exposure")

    row = exposure["items"][0]

    assert row["through_eol_forecast_units"] == 240

    assert row["post_eol_forecast_units"] == 70

    assert row["post_eol_share_pct"] == (
        pytest.approx(70 / 310 * 100)
    )

    queue = service.records(
        "lifecycle_review",
        priority="high",
    )

    signals = {
        item["signal"]
        for item in queue["items"]
    }

    assert "approaching_eol" in signals

    assert "positive_post_eol_forecast" in signals

    assert not report["automatic_actions"]

    print("\nCONFIRMED LIFECYCLE INTEGRATION PASSED")

    print(pd.DataFrame(
        exposure["items"]
    ).to_string(index=False))


def test_stockout_reconstruction_report(workspace):

    from app.pipeline.anomalies.stockouts import (
        StockoutEngine,
    )

    from app.pipeline.anomalies.reconstruction import (
        DemandReconstructor,
    )

    adapter = workspace["adapter"]

    context = adapter.load(
        allow_provisional=True,
    )

    history = context["history"]

    grid = history[
        [
            "Date",
            "SKU_ID",
            "Region",
            "Units_Observed",
            "row_status",
        ]
    ].copy()

    accounting_source = pd.DataFrame({
        "Date": ["2026-10-01"],
        "SKU_ID": ["A"],
        "Region": ["India"],
        "Shipped_Units": [100],
        "Backordered_Units": [40],
        "Lost_Sales": [30],
        "Carried_In_Backlog": [10],
    })

    accounting = StockoutEngine().analyze(
        accounting_source
    )

    reconstructed = DemandReconstructor(
        contracts_confirmed=True,
    ).reconstruct(
        grid,
        accounting,
    )

    reconstructed["final_anomaly"] = "none"

    mask = reconstructed["Date"].eq(
        pd.Timestamp("2026-10-01")
    )

    reconstructed.loc[
        mask,
        "final_anomaly",
    ] = "A13"

    store = AnomalyArtifactStore(
        workspace["root"],
        "stockout_reconstruction",
    )

    store.write_frame(
        "clean/demand_unconstrained.parquet",
        reconstructed,
    )

    store.write_frame(
        "reports/stockout_report.parquet",
        accounting,
    )

    manifest = {
        **workspace["anomalies"],
        "run_id": "stockout_reconstruction",
    }

    store.publish(manifest)

    service = ProductIntelligenceService(
        root=workspace["root"],
        source_adapter=adapter,
    )

    report = service.run(
        allow_provisional=True,
        include_forecast=False,
    )

    stockout = report["summary"]["stockouts"]

    assert stockout["confirmed_stockout_rows"] == 1

    assert stockout[
        "accounting_lost_sales_units"
    ] == 30

    assert stockout[
        "accounting_backordered_units"
    ] == 40

    assert stockout[
        "accounting_carried_in_units"
    ] == 10

    assert stockout[
        "accounting_net_adjustment"
    ] == 60

    assert stockout[
        "observed_comparable_units"
    ] == 2200

    assert stockout[
        "unconstrained_comparable_units"
    ] == 2260

    assert not stockout[
        "lost_sales_coverage_verified"
    ]

    review = service.records(
        "stockout_review",
        stockout_category="confirmed_stockout",
    )

    assert review["total"] == 1

    assert review["items"][0][
        "Demand_Adjustment"
    ] == 60

    assert not report["automatic_actions"]

    print("\nSTOCKOUT REPORT INTEGRATION PASSED")

    print(stockout)


def test_persisted_stockout_and_lifecycle_run_identity(
    product_client,
):

    response = product_client.post(
        "/api/v1/lifecycle/run",
        json={
            "allow_provisional": True,
            "include_forecast": False,
        },
    )

    assert response.status_code == 200

    identifier = response.json()["run_id"]

    lifecycle_response = product_client.get(
        "/api/v1/lifecycle/summary",
        params={"run_id": identifier},
    )

    stockout_response = product_client.get(
        "/api/v1/stockouts/summary",
        params={"run_id": identifier},
    )

    assert lifecycle_response.status_code == 200

    assert stockout_response.status_code == 200

    lifecycle_data = lifecycle_response.json()
    stockout_data = stockout_response.json()

    assert lifecycle_data["run_id"] == (
        stockout_data["run_id"]
    )

    assert lifecycle_data["provenance"] == (
        stockout_data["provenance"]
    )

    assert lifecycle_data["summary"][
        "stockouts"
    ] == stockout_data["summary"]

def test_product_api_concurrent_execution(
    product_client,
    product_service,
):

    product_service.lock.acquire()

    try:

        response = product_client.post(
            "/api/v1/lifecycle/run",
            json={
                "allow_provisional": True,
            },
        )

        assert response.status_code == 409

    finally:

        product_service.lock.release()


def test_stockout_status_api(product_client):

    response = product_client.get(
        "/api/v1/stockouts/status"
    )

    assert response.status_code == 200

    assert response.json()[
        "historical_available"
    ]

    assert not response.json()[
        "source_artifacts_validated"
    ]


def test_product_api_invalid_manifest_id(
    product_client,
):

    response = product_client.get(
        "/api/v1/lifecycle/manifest",
        params={"run_id": "invalid"},
    )

    assert response.status_code == 422


def test_product_api_extra_request_fields(
    product_client,
):

    response = product_client.post(
        "/api/v1/lifecycle/run",
        json={
            "allow_provisional": True,
            "automatic_actions": True,
        },
    )

    assert response.status_code == 422


def test_product_api_missing_optional_exposure(
    product_client,
):

    response = product_client.post(
        "/api/v1/lifecycle/run",
        json={
            "allow_provisional": True,
            "include_forecast": False,
        },
    )

    assert response.status_code == 200

    response = product_client.get(
        "/api/v1/lifecycle/exposure"
    )

    assert response.status_code == 404


def test_product_api_missing_optional_coldstart(
    product_client,
):

    response = product_client.post(
        "/api/v1/lifecycle/run",
        json={
            "allow_provisional": True,
            "include_forecast": False,
        },
    )

    assert response.status_code == 200

    response = product_client.get(
        "/api/v1/lifecycle/coldstart"
    )

    assert response.status_code == 404


def test_product_summary_artifact_integrity(
    product_service,
):

    manifest = product_service.run(
        allow_provisional=True,
    )

    path = (
        product_service.report_root
        / manifest["artifacts"][
            "summary.json"
        ]["path"]
    )

    path.write_text(
        '{"production_ready": true}',
        encoding="utf-8",
    )

    with pytest.raises(
        (ValueError, RuntimeError)
    ):

        product_service.summary()


def test_product_report_invalid_page_size(
    product_service,
):

    with pytest.raises(ValueError):

        product_service.records(
            "portfolio",
            limit=501,
        )


def test_product_report_negative_offset(
    product_service,
):

    with pytest.raises(ValueError):

        product_service.records(
            "portfolio",
            offset=-1,
        )


def test_product_report_invalid_summary_section(
    product_service,
):

    product_service.run(
        allow_provisional=True,
    )

    with pytest.raises(ValueError):

        product_service.summary(
            section="unsupported"
        )
