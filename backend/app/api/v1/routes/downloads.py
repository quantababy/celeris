"""Read-only, allowlisted exports of published analytical artifacts."""
from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import Response

from app.services.analytics_service import analytics_service, USABLE

router = APIRouter(prefix="/downloads", tags=["Downloads"])

EXPORTS = {
    "submission": ("forecasting", ("submission.csv", "submission.preview.csv"), "Competition predictions"),
    "forecast": ("forecasting", ("forecasts/forecast_p10_p50_p90.parquet",), "Forecast and uncertainty"),
    "metrics": ("forecasting", ("forecasts/backtest_metrics.parquet",), "Backtest metrics"),
    "validation": ("forecasting", ("reports/submission_validation.json",), "Submission validation"),
    "cleaning": ("cleaning", ("reports/dq_report.json",), "Data quality report"),
    "demand": ("anomalies", ("clean/demand_unconstrained.parquet",), "Reconstructed demand"),
    "anomalies": ("anomalies", ("reports/anomaly_register.parquet",), "Anomaly register"),
    "stockouts": ("anomalies", ("reports/stockout_report.parquet",), "Stockout reconciliation"),
    "features": ("features", ("features/feature_registry.json",), "Feature registry"),
}


def selected(manifests, key):
    stage, names, title = EXPORTS[key]
    manifest = manifests.get(stage) or {}
    artifacts = manifest.get("artifacts", {})
    name = next((n for n in names if n in artifacts), None)
    current = all(
        (manifests.get(upstream) or {}).get("run_id") == manifest.get("upstream_runs", {}).get(upstream)
        and (manifests.get(upstream) or {}).get("status") in USABLE
        for upstream in ("cleaning", "anomalies", "features", "backtesting")
    ) if stage == "forecasting" else True
    available = bool(name and current and manifest.get("status") in USABLE)
    return manifest, name, {
        "id": key, "title": title, "stage": stage,
        "available": available, "run_id": manifest.get("run_id"),
        "filename": Path(name).name if name else None,
        "rows": artifacts.get(name, {}).get("rows"),
        "size_bytes": artifacts.get(name, {}).get("size_bytes"),
        "provisional": manifest.get("status") != "completed" or (stage == "forecasting" and not manifest.get("ready_for_production", False)),
    }


@router.get("")
def catalog():
    manifests = analytics_service.manifests()
    return {"items": [selected(manifests, key)[2] for key in EXPORTS]}


@router.get("/{key}")
def download(key: str, run_id: str):
    if key not in EXPORTS:
        raise HTTPException(404, "Unknown export")
    manifest, name, item = selected(analytics_service.manifests(), key)
    if not item["available"] or run_id != item["run_id"]:
        raise HTTPException(409, "Export unavailable or run changed; refresh catalog")
    try:
        path = Path(analytics_service.artifact(manifest, name))
        expected = (analytics_service.root / "runs" / run_id / name).resolve()
        if path.resolve() != expected or path.stat().st_size > 64 * 1024 * 1024:
            raise ValueError("Invalid export path or size")
        data = path.read_bytes()
        import hashlib
        if hashlib.sha256(data).hexdigest() != manifest["artifacts"][name]["sha256"]:
            raise ValueError("Export checksum mismatch")
    except (ValueError, OSError, KeyError) as error:
        raise HTTPException(409, "Export integrity validation failed") from error
    return Response(data, media_type={".csv": "text/csv", ".json": "application/json"}.get(path.suffix, "application/octet-stream"), headers={
        "Content-Disposition": f'attachment; filename="{Path(name).name}"',
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
    })
