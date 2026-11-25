
from datetime import datetime, timezone

from fastapi import APIRouter

from app.core.config import settings
from app.schemas.system import (
    DatasetStatus,
    ForecastWindow,
    HealthResponse,
)


router = APIRouter(
    tags=["System"],
)


@router.get(
    "/health",
    response_model=HealthResponse,
)
def health_check() -> HealthResponse:

    files = sorted(
        path.name
        for path in settings.RAW_DIR.iterdir()
        if path.is_file()
        and path.suffix.lower() == ".csv"
    ) if settings.RAW_DIR.exists() else []

    return HealthResponse(
        service=settings.APP_NAME,
        version=settings.APP_VERSION,
        status="ok",
        environment=settings.APP_ENV,
        timestamp=datetime.now(timezone.utc),
        datasets=DatasetStatus(
            expected=7,
            found=len(files),
            files=files,
            ready=False,
        ),
        forecast_window=ForecastWindow(
            start=settings.FORECAST_START,
            end=settings.FORECAST_END,
            horizon_months=settings.FORECAST_HORIZON,
        ),
    )
