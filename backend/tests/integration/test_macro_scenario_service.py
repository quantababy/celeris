
from datetime import date

import pytest
import yaml

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.routes import (
    macro_scenarios,
)

from app.pipeline.simulation.macro_contracts import (
    MacroScenarioRequest,
)

from app.services.macro_scenario_service import (
    MacroScenarioService,
)

from app.services.scenario_service import (
    ScenarioUnavailable,
)


@pytest.fixture
def service(tmp_path):

    path = tmp_path / "simulation.yaml"

    path.write_text(

        yaml.safe_dump({

            "macro_simulation": {

                "enabled": True,

                "limits": {

                    "maximum_assumptions":
                        10,

                    "maximum_forecast_rows":
                        100000,
                },
            },
        }),

        encoding="utf-8",
    )

    return MacroScenarioService(

        root=tmp_path,

        config_path=path,
    )


def request():

    return {

        "name":
            "Synthetic macro scenario",

        "baseline_run_id":
            "baseline",

        "origin":
            "2026-10-01",

        "shocks":
            [],

        "allow_provisional":
            True,
    }


def test_disabled_simulation(tmp_path):

    config = tmp_path / "simulation.yaml"

    config.write_text(

        "macro_simulation:\n  enabled: false\n",

        encoding="utf-8",
    )

    engine = MacroScenarioService(

        root=tmp_path,

        config_path=config,
    )

    with pytest.raises(
        ScenarioUnavailable,
        match="disabled",
    ):

        engine.dimensions()


def test_missing_baseline(service):

    with pytest.raises(
        ScenarioUnavailable,
        match="baseline",
    ):

        service.dimensions()


def test_missing_baseline_execution(service):

    with pytest.raises(
        ScenarioUnavailable,
    ):

        service.run(
            request()
        )


def test_lock_released_after_error(service):

    with pytest.raises(
        ScenarioUnavailable,
    ):

        service.run(
            request()
        )

    acquired = service.lock.acquire(
        blocking=False
    )

    assert acquired

    service.lock.release()


def test_concurrent_execution(service):

    service.lock.acquire()

    try:

        with pytest.raises(
            RuntimeError,
            match="already running",
        ):

            service.run(
                request()
            )

    finally:

        service.lock.release()


def test_api_dependency_gate(
    service,
    monkeypatch,
):

    monkeypatch.setattr(

        macro_scenarios,

        "macro_scenario_service",

        service,
    )

    app = FastAPI()

    app.include_router(

        macro_scenarios.router,

        prefix="/api/v1",
    )

    client = TestClient(app)

    response = client.get(

        "/api/v1/macro-scenarios/baseline"
    )

    assert response.status_code == 409


def test_api_invalid_origin(
    service,
    monkeypatch,
):

    monkeypatch.setattr(

        macro_scenarios,

        "macro_scenario_service",

        service,
    )

    app = FastAPI()

    app.include_router(

        macro_scenarios.router,

        prefix="/api/v1",
    )

    client = TestClient(app)

    payload = request()

    payload["origin"] = "2026-10-15"

    response = client.post(

        "/api/v1/macro-scenarios/run",

        json=payload,
    )

    assert response.status_code == 422


def test_api_historical_modification(
    service,
    monkeypatch,
):

    monkeypatch.setattr(

        macro_scenarios,

        "macro_scenario_service",

        service,
    )

    app = FastAPI()

    app.include_router(

        macro_scenarios.router,

        prefix="/api/v1",
    )

    client = TestClient(app)

    payload = request()

    payload["shocks"] = [{

        "shock_id":
            "historical_change",

        "indicator":
            "ipi",

        "operation":
            "percentage",

        "magnitude":
            10,

        "start":
            "2026-09-01",

        "end":
            "2026-10-01",

        "rationale":
            "Invalid historical modification",
    }]

    response = client.post(

        "/api/v1/macro-scenarios/run",

        json=payload,
    )

    assert response.status_code == 422
