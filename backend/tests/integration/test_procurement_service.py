
import pandas as pd
import pytest

from fastapi import FastAPI
from fastapi.testclient import TestClient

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
    read_forecast_manifest,
)

from app.services.scenario_service import (
    ScenarioService,
)

from app.services.procurement_service import (
    ProcurementService,
)

from app.pipeline.procurement.forecast_adapter import (
    ProcurementUnavailable,
)

from app.api.v1.routes import (
    procurement,
)


BASELINE_ARTIFACT = (
    "forecasts/forecast_p10_p50_p90.parquet"
)


@pytest.fixture
def workspace(tmp_path):

    ArtifactStore(
        tmp_path,
        "ws1",
    ).publish({

        "run_id": "ws1",

        "status":
            "completed_provisional",
    })

    AnomalyArtifactStore(
        tmp_path,
        "ws2",
    ).publish({

        "run_id": "ws2",

        "status":
            "completed_provisional",

        "upstream_run_id":
            "ws1",
    })

    FeatureArtifactStore(
        tmp_path,
        "ws3",
    ).publish({

        "run_id": "ws3",

        "status":
            "completed_provisional",

        "upstream_run_id":
            "ws2",

        "cleaning_run_id":
            "ws1",
    })

    BacktestArtifactStore(
        tmp_path,
        "ws4",
    ).publish({

        "run_id": "ws4",

        "status":
            "completed_provisional",

        "upstream_run_id":
            "ws3",
    })

    dates = pd.date_range(

        "2026-11-01",

        periods=3,

        freq="MS",
    )

    frame = pd.DataFrame({

        "Origin":
            pd.Timestamp("2026-10-01"),

        "Target_Date":
            dates,

        "Horizon":
            [1, 2, 3],

        "SKU_ID":
            "A",

        "Region":
            "India",

        "Product_Family":
            "Brakes",

        "Point_Forecast":
            [3000.0, 6200.0, 3100.0],

        "Quantile_Method":
            "synthetic",

        "Lifecycle_Fixed_Zero":
            False,
    })

    frame["P10"] = (
        frame["Point_Forecast"] * 0.8
    )

    frame["P50"] = (
        frame["Point_Forecast"]
    )

    frame["P90"] = (
        frame["Point_Forecast"] * 1.2
    )

    store = ForecastArtifactStore(

        tmp_path,

        "baseline",
    )

    store.write_frame(

        BASELINE_ARTIFACT,

        frame,
    )

    manifest = store.publish({

        "run_id":
            "baseline",

        "status":
            "completed_provisional",

        "ready_for_production":
            False,

        "upstream_runs": {

            "cleaning":
                "ws1",

            "anomalies":
                "ws2",

            "features":
                "ws3",

            "backtesting":
                "ws4",
        },
    })

    return {

        "root":
            tmp_path,

        "manifest":
            manifest,

        "service":
            ProcurementService(
                tmp_path
            ),
    }


def payload(**changes):

    return {

        "name":
            "November procurement",

        "planning_date":
            "2026-11-21",

        "source": {

            "kind":
                "baseline",

            "baseline_run_id":
                "baseline",
        },

        "records": [{

            "inventory": {

                "sku": "A",

                "region": "India",

                "as_of": "2026-11-21",

                "on_hand": 1200,

                "on_order": 400,

                "backorders": 100,
            },

            "supplier": {

                "lead_time_days": 20,

                "review_days": 10,

                "minimum_order_quantity": 500,

                "pack_size": 100,

                "unit_cost": 50,

                "currency": "INR",
            },

            "safety_stock": {

                "method": "manual",

                "manual_units": 300,

                "evidence_reference":
                    "Synthetic buffer",
            },
        }],

        "input_reference":
            "Synthetic inventory snapshot",

        "allow_provisional":
            True,

        "compare_with_baseline":
            True,

        **changes,
    }


@pytest.fixture
def scenario(workspace):

    return ScenarioService(

        workspace["root"]

    ).run({

        "name":
            "Demand expansion",

        "baseline_run_id":
            "baseline",

        "allow_provisional":
            True,

        "shocks": [{

            "shock_id":
                "expansion",

            "name":
                "Demand growth",

            "percentage":
                20,

            "scope":
                {},

            "rationale":
                "Synthetic demand scenario",
        }],
    })


def test_missing_baseline(tmp_path):

    service = ProcurementService(
        tmp_path
    )

    with pytest.raises(
        ProcurementUnavailable
    ):

        service.dimensions()


def test_baseline_dimensions(workspace):

    result = workspace[
        "service"
    ].dimensions()

    assert result["run_id"] == "baseline"

    assert result["series"] == [{

        "SKU_ID": "A",

        "Region": "India",
    }]


def test_baseline_procurement(workspace):

    result = workspace["service"].run(
        payload()
    )

    assert result["status"] == "completed"

    assert result["summary"][
        "complete_recommended_units"
    ] == 3800

    assert not result["production_ready"]


def test_provisional_permission(workspace):

    with pytest.raises(
        ProcurementUnavailable
    ):

        workspace["service"].run(

            payload(
                allow_provisional=False
            )
        )


def test_scenario_procurement(
    workspace,
    scenario,
):

    result = workspace["service"].run(

        payload(

            source={

                "kind": "direct_scenario",

                "baseline_run_id": "baseline",

                "scenario_id":
                    scenario["scenario_id"],
            }
        )
    )

    assert result["summary"][
        "complete_recommended_units"
    ] == 4800

    assert result["comparison_summary"][
        "complete_delta_order_units"
    ] == 1000

    assert result["comparison_summary"][
        "known_delta_cost_by_currency"
    ]["INR"] == 50000


def test_scenario_method_mismatch(
    workspace,
    scenario,
):

    with pytest.raises(
        ValueError,
        match="method",
    ):

        workspace["service"].run(

            payload(

                source={

                    "kind": "macro_scenario",

                    "baseline_run_id": "baseline",

                    "scenario_id":
                        scenario["scenario_id"],
                }
            )
        )


def test_saved_plan_retrieval(workspace):

    service = workspace["service"]

    result = service.run(
        payload()
    )

    restored = service.get(
        result["plan_id"]
    )

    assert restored["summary"] == (
        result["summary"]
    )

    assert restored["baseline_is_latest"]


def test_priority_filter(workspace):

    service = workspace["service"]

    result = service.run(
        payload()
    )

    high = service.results(

        result["plan_id"],

        priority="high",
    )

    normal = service.results(

        result["plan_id"],

        priority="normal",
    )

    assert high["total"] == 1

    assert normal["total"] == 0


def test_missing_comparison_report(workspace):

    service = workspace["service"]

    result = service.run(
        payload()
    )

    with pytest.raises(FileNotFoundError):

        service.results(

            result["plan_id"],

            report="comparison",
        )


def test_saved_comparison(
    workspace,
    scenario,
):

    service = workspace["service"]

    result = service.run(

        payload(

            source={

                "kind": "direct_scenario",

                "baseline_run_id": "baseline",

                "scenario_id":
                    scenario["scenario_id"],
            }
        )
    )

    report = service.results(

        result["plan_id"],

        report="comparison",
    )

    assert report["items"][0][
        "delta_order_units"
    ] == 1000


def test_baseline_manifest_immutable(workspace):

    workspace["service"].run(
        payload()
    )

    assert read_forecast_manifest(

        workspace["root"]

    ) == workspace["manifest"]


def test_unknown_series(workspace):

    source = payload()

    source["records"][0]["inventory"][
        "sku"
    ] = "UNKNOWN"

    result = workspace["service"].run(
        source
    )

    assert result["summary"][
        "complete_recommended_units"
    ] is None


def test_tampered_forecast_rejected(workspace):

    metadata = workspace["manifest"][
        "artifacts"
    ][BASELINE_ARTIFACT]

    path = (

        workspace["root"]

        / metadata["path"]
    )

    with path.open("ab") as file:

        file.write(b"tampered")

    with pytest.raises(ValueError):

        workspace["service"].run(
            payload()
        )


def test_tampered_plan_rejected(workspace):

    service = workspace["service"]

    result = service.run(
        payload()
    )

    path = (

        workspace["root"]

        / "procurement"

        / result["artifacts"][
            "recommendations.parquet"
        ]["path"]
    )

    with path.open("ab") as file:

        file.write(b"tampered")

    with pytest.raises(ValueError):

        service.results(
            result["plan_id"]
        )


def test_api_execution(
    workspace,
    monkeypatch,
):

    monkeypatch.setattr(

        procurement,

        "procurement_service",

        workspace["service"],
    )

    app = FastAPI()

    app.include_router(

        procurement.router,

        prefix="/api/v1",
    )

    client = TestClient(app)

    baseline = client.get(

        "/api/v1/procurement/baseline"
    )

    assert baseline.status_code == 200

    response = client.post(

        "/api/v1/procurement/run",

        json=payload(),
    )

    assert response.status_code == 200, (
        response.text
    )

    result = response.json()

    identifier = result["plan_id"]

    report = client.get(

        f"/api/v1/procurement/{identifier}"
    )

    assert report.status_code == 200

    rows = client.get(

        f"/api/v1/procurement/{identifier}/results"
    )

    assert rows.status_code == 200

    assert rows.json()["total"] == 1

    print("\nPROCUREMENT PLAN SUMMARY")

    print(result["summary"])

    print("\nRECOMMENDATIONS")

    print(

        pd.DataFrame(
            rows.json()["items"]
        ).to_string(index=False)
    )

    print("\nPROCUREMENT API SMOKE TEST PASSED")


from app.pipeline.procurement.forecast_adapter import (
    ProcurementForecastAdapter,
)

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
)


def test_scenario_artifact_tampering(
    workspace,
    scenario,
):

    path = (
        workspace["root"]
        / "scenarios"
        / scenario["artifacts"][
            "records.parquet"
        ]["path"]
    )

    with path.open("ab") as file:
        file.write(b"tampered")

    with pytest.raises(ValueError):

        workspace["service"].run(
            payload(
                source={
                    "kind": "direct_scenario",
                    "baseline_run_id": "baseline",
                    "scenario_id":
                        scenario["scenario_id"],
                }
            )
        )


def test_stale_baseline_rejected(workspace):

    with pytest.raises(
        ProcurementUnavailable
    ):

        workspace["service"].run(
            payload(
                source={
                    "kind": "baseline",
                    "baseline_run_id": "older_run",
                }
            )
        )


def test_outside_forecast_horizon(workspace):

    request = payload(
        planning_date="2027-03-01"
    )

    request["records"][0][
        "inventory"
    ]["as_of"] = "2027-03-01"

    with pytest.raises(
        ValueError,
        match="outside forecast horizon",
    ):
        workspace["service"].run(request)


def test_invalid_plan_identifier(workspace):

    with pytest.raises(ValueError):

        workspace["service"].get(
            "../invalid"
        )


def test_missing_plan(workspace):

    with pytest.raises(FileNotFoundError):

        workspace["service"].get(
            "a" * 32
        )


def test_invalid_report_type(workspace):

    with pytest.raises(ValueError):

        workspace["service"].results(
            "a" * 32,
            report="../private",
        )


def test_invalid_report_pagination(workspace):

    with pytest.raises(ValueError):

        workspace["service"].results(
            "a" * 32,
            limit=501,
        )


def test_invalid_priority(workspace):

    with pytest.raises(ValueError):

        workspace["service"].results(
            "a" * 32,
            priority="invalid",
        )


def test_unknown_forecast_remains_unknown(
    workspace,
):

    raw = pd.DataFrame({

        "Origin": pd.Timestamp(
            "2026-10-01"
        ),

        "Target_Date": pd.Timestamp(
            "2026-11-01"
        ),

        "SKU_ID": ["A"],

        "Region": ["India"],

        "Horizon": [1],

        "Scenario_Units": [
            float("nan")
        ],
    })

    result = ProcurementForecastAdapter.prepare(
        raw,
        "Scenario_Units",
    )

    assert result[
        "Point_Forecast"
    ].isna().all()

    assert set(FORECAST_KEYS).issubset(
        result.columns
    )


def test_disabled_forecast_source(workspace):

    from app.pipeline.procurement.planning_contracts import (
        DemandSource,
    )

    adapter = ProcurementForecastAdapter(

        workspace["root"],

        config={
            "planning": {
                "allow_baseline_forecasts": False,
            },
        },
    )

    with pytest.raises(
        ProcurementUnavailable,
        match="disabled",
    ):

        adapter.load(
            DemandSource(
                kind="baseline",
                baseline_run_id="baseline",
            )
        )


@pytest.mark.parametrize(
    "value",
    [-1.0, float("inf")],
)
def test_invalid_forecast_demand(value):

    frame = pd.DataFrame({

        "Origin": pd.Timestamp(
            "2026-10-01"
        ),

        "Target_Date": pd.Timestamp(
            "2026-11-01"
        ),

        "SKU_ID": ["A"],

        "Region": ["India"],

        "Horizon": [1],

        "Point_Forecast": [value],
    })

    with pytest.raises(ValueError):

        ProcurementForecastAdapter.prepare(
            frame,
            "Point_Forecast",
        )


@pytest.fixture
def procurement_client(
    workspace,
    monkeypatch,
):

    monkeypatch.setattr(
        procurement,
        "procurement_service",
        workspace["service"],
    )

    app = FastAPI()

    app.include_router(
        procurement.router,
        prefix="/api/v1",
    )

    return TestClient(app)


def test_api_missing_plan(
    procurement_client,
):

    response = procurement_client.get(
        "/api/v1/procurement/" + "a" * 32
    )

    assert response.status_code == 404


def test_api_invalid_identifier(
    procurement_client,
):

    response = procurement_client.get(
        "/api/v1/procurement/invalid"
    )

    assert response.status_code == 422


def test_api_missing_provisional_permission(
    procurement_client,
):

    response = procurement_client.post(
        "/api/v1/procurement/run",
        json=payload(
            allow_provisional=False
        ),
    )

    assert response.status_code == 409


def test_api_concurrent_execution(
    workspace,
    procurement_client,
):

    service = workspace["service"]

    service.lock.acquire()

    try:

        response = procurement_client.post(
            "/api/v1/procurement/run",
            json=payload(),
        )

        assert response.status_code == 409

    finally:

        service.lock.release()


def test_api_invalid_inventory(
    procurement_client,
):

    request = payload()

    request["records"][0][
        "inventory"
    ]["on_hand"] = -10

    response = procurement_client.post(
        "/api/v1/procurement/run",
        json=request,
    )

    assert response.status_code == 422


def test_api_invalid_report(
    procurement_client,
):

    response = procurement_client.get(

        "/api/v1/procurement/"
        + "a" * 32
        + "/results",

        params={
            "report": "unsupported",
        },
    )

    assert response.status_code == 422


def test_api_invalid_pagination(
    procurement_client,
):

    response = procurement_client.get(

        "/api/v1/procurement/"
        + "a" * 32
        + "/results",

        params={
            "limit": 501,
        },
    )

    assert response.status_code == 422


def test_api_missing_comparison(
    procurement_client,
):

    created = procurement_client.post(
        "/api/v1/procurement/run",
        json=payload(),
    )

    assert created.status_code == 200

    identifier = created.json()[
        "plan_id"
    ]

    response = procurement_client.get(

        f"/api/v1/procurement/{identifier}/results",

        params={
            "report": "comparison",
        },
    )

    assert response.status_code == 404


def test_scenario_discovery(
    workspace,
    scenario,
):

    result = workspace[
        "service"
    ].available_scenarios()

    assert result["baseline_run_id"] == (
        "baseline"
    )

    assert result["total"] == 1

    item = result["items"][0]

    assert item["scenario_id"] == (
        scenario["scenario_id"]
    )

    assert item["kind"] == "direct_scenario"


def test_empty_scenario_discovery(workspace):

    result = workspace[
        "service"
    ].available_scenarios()

    assert result["total"] == 0

    assert result["items"] == []


def test_api_scenario_discovery(
    procurement_client,
    scenario,
):

    response = procurement_client.get(
        "/api/v1/procurement/scenarios"
    )

    assert response.status_code == 200

    assert response.json()["total"] == 1

    assert response.json()["items"][0][
        "scenario_id"
    ] == scenario["scenario_id"]


def demand_guard(root, allow_provisional=True):
    from app.core.config import settings
    from app.services.analytics_service import AnalyticsService
    from app.pipeline.exceptions.source_lineage import (
        ExceptionLineageValidator, ExceptionConfigurationVerifier,
    )
    from app.pipeline.exceptions.scenario_lineage import ProcurementDemandLineage
    return ProcurementDemandLineage(
        root, ExceptionLineageValidator(AnalyticsService(root).manifests()),
        ExceptionConfigurationVerifier(settings.BASE_DIR / "config"), allow_provisional,
    )


def test_exception_demand_lineage_real_baseline(workspace):
    plan = workspace["service"].run(payload())
    guard = demand_guard(workspace["root"])
    result = guard.verify(plan)
    assert result["kind"] == "baseline"
    assert result["baseline_sha256"] == result["selected_sha256"]
    assert result["stored_dependency_integrity_verified"] is True
    guard.revalidate()


def test_exception_demand_lineage_real_direct(workspace, scenario):
    plan = workspace["service"].run(payload(source={
        "kind": "direct_scenario", "baseline_run_id": "baseline",
        "scenario_id": scenario["scenario_id"],
    }))
    guard = demand_guard(workspace["root"])
    result = guard.verify(plan)
    assert result["scenario_id"] == scenario["scenario_id"]
    assert result["selected_sha256"] == scenario["artifacts"]["records.parquet"]["sha256"]
    assert result["stored_dependency_integrity_verified"] is True
    assert not result["model_parity_recomputed"]
    guard.revalidate()


@pytest.mark.parametrize("damage", [
    "baseline_hash", "selected_hash", "wrong_method", "wrong_identity",
    "cross_run_path", "wrong_origin", "relabel_baseline", "definition",
    "artifact_bytes", "missing_scenario", "unauthorized", "stale_baseline",
])
def test_exception_demand_lineage_rejects(workspace, scenario, damage):
    from copy import deepcopy
    from uuid import uuid4
    from app.pipeline.ingestion.runner import atomic_write_json
    from app.pipeline.exceptions.source_registry import (
        ExceptionSourceIntegrityError, ExceptionSourceUnavailable,
    )
    plan = workspace["service"].run(payload(source={
        "kind": "direct_scenario", "baseline_run_id": "baseline",
        "scenario_id": scenario["scenario_id"],
    }))
    root = workspace["root"]
    source = plan["source"]
    saved = deepcopy(scenario)
    manifest_path = root / "scenarios" / "runs" / scenario["scenario_id"] / "scenario_manifest.json"
    expected = ExceptionSourceIntegrityError
    if damage == "baseline_hash":
        source["baseline_sha256"] = "0" * 64
    elif damage == "selected_hash":
        source["selected_sha256"] = "0" * 64
    elif damage == "wrong_origin":
        source["origin"] = "2020-01-01"
    elif damage == "relabel_baseline":
        source.update(kind="baseline", scenario_id=None)
    elif damage == "wrong_method":
        saved["method"] = "frozen_model_delta"
        atomic_write_json(manifest_path, saved)
    elif damage == "wrong_identity":
        saved["scenario_id"] = uuid4().hex
        atomic_write_json(manifest_path, saved)
    elif damage == "cross_run_path":
        saved["artifacts"]["records.parquet"]["path"] = "runs/other/records.parquet"
        atomic_write_json(manifest_path, saved)
    elif damage == "definition":
        saved["definition"]["name"] = "Changed definition"
        atomic_write_json(manifest_path, saved)
    elif damage == "artifact_bytes":
        path = root / "scenarios" / saved["artifacts"]["records.parquet"]["path"]
        with path.open("ab") as file:
            file.write(b"corrupt")
    elif damage == "missing_scenario":
        manifest_path.unlink()
        expected = ExceptionSourceUnavailable
    elif damage == "unauthorized":
        expected = ExceptionSourceUnavailable
    elif damage == "stale_baseline":
        source["baseline_run_id"] = "older"
        expected = ExceptionSourceUnavailable
    with pytest.raises(expected):
        demand_guard(root, allow_provisional=damage != "unauthorized").verify(plan)
