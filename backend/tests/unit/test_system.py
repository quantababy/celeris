
from fastapi.testclient import TestClient

from app.main import app


def test_root():

    with TestClient(app) as client:
        response = client.get("/")

    assert response.status_code == 200
    assert response.json()["status"] == "running"


def test_health():

    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    assert response.status_code == 200

    data = response.json()

    assert data["status"] == "ok"
    assert data["datasets"]["expected"] == 7
    assert data["datasets"]["found"] >= 0
    assert isinstance(data["datasets"]["files"], list)


def test_forecast_window():

    with TestClient(app) as client:
        response = client.get("/api/v1/health")

    window = response.json()["forecast_window"]

    assert window["start"] == "2026-11-01"
    assert window["end"] == "2028-05-01"
    assert window["horizon_months"] == 19
