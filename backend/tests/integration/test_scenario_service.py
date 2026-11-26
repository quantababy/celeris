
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

from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)

from app.services.scenario_service import (
    ScenarioService,
    ScenarioUnavailable,
    BASELINE_ARTIFACT,
)

from app.api.v1.routes import scenarios


@pytest.fixture
def workspace(tmp_path):

    ArtifactStore(
        tmp_path, "ws1"
    ).publish({
        "run_id": "ws1",
        "status": "completed_provisional",
    })

    AnomalyArtifactStore(
        tmp_path, "ws2"
    ).publish({
        "run_id": "ws2",
        "status": "completed_provisional",
        "upstream_run_id": "ws1",
    })

    FeatureArtifactStore(
        tmp_path, "ws3"
    ).publish({
        "run_id": "ws3",
        "status": "completed_provisional",
        "upstream_run_id": "ws2",
        "cleaning_run_id": "ws1",
    })

    BacktestArtifactStore(
        tmp_path, "ws4"
    ).publish({
        "run_id": "ws4",
        "status": "completed_provisional",
        "upstream_run_id": "ws3",
    })

    dates = pd.date_range(
        "2026-11-01",
        periods=19,
        freq="MS",
    )

    frame = pd.DataFrame({

        "Origin": pd.Timestamp(
            "2026-10-01"
        ),

        "Target_Date": dates,

        "Horizon": range(1, 20),

        "SKU_ID": "A",

        "Region": "India",

        "Product_Family": "Brakes",

        "Point_Forecast": 100.0,

        "P10": 80.0,

        "P50": 100.0,

        "P90": 120.0,

        "Quantile_Method":
            "empirical_residual",

        "Lifecycle_Fixed_Zero": False,
    })

    store = ForecastArtifactStore(
        tmp_path,
        "baseline",
    )

    store.write_frame(
        BASELINE_ARTIFACT,
        frame,
    )

    store.publish({
        "run_id": "baseline",

        "status": "completed_provisional",

        "ready_for_production": False,

        "upstream_runs": {
            "cleaning": "ws1",
            "anomalies": "ws2",
            "features": "ws3",
            "backtesting": "ws4",
        },
    })

    return tmp_path


def request():

    return {
        "name": "Regional expansion",

        "baseline_run_id": "baseline",

        "allow_provisional": True,

        "shocks": [{
            "shock_id": "expansion",

            "name": "Regional expansion",

            "percentage": 20,

            "scope": {
                "region": "India"
            },

            "rationale":
                "Synthetic planning assumption",
        }],
    }


def test_missing_baseline(tmp_path):

    with pytest.raises(
        ScenarioUnavailable
    ):

        ScenarioService(
            tmp_path
        ).dimensions()


def test_baseline_dimensions(workspace):

    result = ScenarioService(
        workspace
    ).dimensions()

    assert result["run_id"] == "baseline"

    assert result["SKU_ID"] == ["A"]

    assert result["start"] == (
        "2026-11-01"
    )

    assert result["end"] == (
        "2028-05-01"
    )


def test_scenario_persistence(workspace):

    service = ScenarioService(
        workspace
    )

    result = service.run(
        request()
    )

    assert result["status"] == "completed"

    assert result["summary"][
        "baseline_units"
    ] == 1900

    assert result["summary"][
        "scenario_units"
    ] == 2280

    assert not result["production_ready"]

    restored = service.get(
        result["scenario_id"]
    )

    assert restored["summary"] == (
        result["summary"]
    )


def test_monthly_results(workspace):

    service = ScenarioService(
        workspace
    )

    result = service.run(
        request()
    )

    report = service.results(
        result["scenario_id"],

        report="monthly",
    )

    assert report["total"] == 19

    assert all(
        row["scenario_units"] == 120

        for row in report["items"]
    )


def test_result_pagination(workspace):

    service = ScenarioService(
        workspace
    )

    result = service.run(
        request()
    )

    report = service.results(
        result["scenario_id"],

        report="records",

        limit=5,
        offset=5,
    )

    assert len(
        report["items"]
    ) == 5

    assert report["total"] == 19


def test_baseline_immutable(workspace):

    service = ScenarioService(
        workspace
    )

    manifest, path, _ = service.baseline()

    before = fingerprint_file(
        path
    )

    service.run(
        request()
    )

    after = fingerprint_file(
        path
    )

    assert before["sha256"] == (
        after["sha256"]
    )

    assert read_forecast_manifest(
        workspace
    ) == manifest


def test_provisional_requires_permission(
    workspace,
):

    source = request()

    source["allow_provisional"] = False

    with pytest.raises(
        ScenarioUnavailable
    ):

        ScenarioService(
            workspace
        ).run(source)


def test_stale_baseline(workspace):

    source = request()

    source["baseline_run_id"] = (
        "previous_baseline"
    )

    with pytest.raises(
        ScenarioUnavailable
    ):

        ScenarioService(
            workspace
        ).run(source)


def test_invalid_scenario_identifier(
    workspace,
):

    with pytest.raises(ValueError):

        ScenarioService(
            workspace
        ).get("../forecast_manifest")


def test_api_execution(
    workspace,
    monkeypatch,
):

    monkeypatch.setattr(
        scenarios,
        "scenario_service",
        ScenarioService(workspace),
    )

    app = FastAPI()

    app.include_router(
        scenarios.router,
        prefix="/api/v1",
    )

    client = TestClient(app)

    response = client.post(
        "/api/v1/scenarios/run",
        json=request(),
    )

    assert response.status_code == 200

    result = response.json()

    assert result["summary"][
        "delta_units"
    ] == 380

    identifier = result[
        "scenario_id"
    ]

    retrieved = client.get(
        f"/api/v1/scenarios/{identifier}/results"
    )

    assert retrieved.status_code == 200

    assert retrieved.json()[
        "total"
    ] == 19

    print("\nSCENARIO SIMULATION SUMMARY")

    print(result["summary"])

    print("\nSCENARIO SENSITIVITY")

    print(
        client.get(
            f"/api/v1/scenarios/{identifier}/results",

            params={
                "report": "sensitivity",
            },
        ).json()
    )

    print("\nSCENARIO SMOKE TEST PASSED")
