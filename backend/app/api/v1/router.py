
from fastapi import APIRouter

from app.api.v1.routes import (
    system,
    ingestion,
    cleaning,
    anomalies,
    features,
    forecasts,
    analytics,
    scenarios,
    macro_scenarios,
    procurement,
    stockouts,
    lifecycle,
    exceptions,
)


api_router = APIRouter()

api_router.include_router(system.router)
api_router.include_router(ingestion.router)
api_router.include_router(cleaning.router)
api_router.include_router(anomalies.router)
api_router.include_router(features.router)
api_router.include_router(forecasts.router)
api_router.include_router(analytics.router)
api_router.include_router(scenarios.router)
api_router.include_router(macro_scenarios.router)
api_router.include_router(procurement.router)
api_router.include_router(lifecycle.router)
api_router.include_router(stockouts.router)
api_router.include_router(
    exceptions.router
)

from app.api.v1.routes import downloads

api_router.include_router(downloads.router)
