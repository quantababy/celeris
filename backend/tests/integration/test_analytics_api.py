
from fastapi import FastAPI

from fastapi.testclient import (
    TestClient,
)

from app.api.v1.routes import analytics

from app.services.analytics_service import (
    AnalyticsService,
)


def client_for(tmp_path, monkeypatch):

    monkeypatch.setattr(
        analytics,
        "analytics_service",
        AnalyticsService(tmp_path),
    )

    app = FastAPI()

    app.include_router(
        analytics.router,
        prefix="/api/v1",
    )

    return TestClient(app)


def test_status_without_artifacts(
    tmp_path,
    monkeypatch,
):

    client = client_for(
        tmp_path,
        monkeypatch,
    )

    response = client.get(
        "/api/v1/analytics/status"
    )

    assert response.status_code == 200

    assert response.json()[
        "cleaning"
    ]["status"] == "not_started"


def test_summary_dependency_gate(
    tmp_path,
    monkeypatch,
):

    client = client_for(
        tmp_path,
        monkeypatch,
    )

    response = client.get(
        "/api/v1/analytics/summary"
    )

    assert response.status_code == 409


def test_invalid_date_range(
    tmp_path,
    monkeypatch,
):

    client = client_for(
        tmp_path,
        monkeypatch,
    )

    response = client.get(
        "/api/v1/analytics/monthly",

        params={
            "start": "2025-02-01",
            "end": "2024-01-01",
        },
    )

    assert response.status_code == 422


def test_invalid_limit(
    tmp_path,
    monkeypatch,
):

    client = client_for(
        tmp_path,
        monkeypatch,
    )

    response = client.get(
        "/api/v1/analytics/contributions",

        params={
            "limit": 1000,
        },
    )

    assert response.status_code == 422
