from fastapi import APIRouter

from app.api.v1.routes import (
    system,
    ingestion,
    cleaning,
    anomalies,
)


api_router = APIRouter()

api_router.include_router(system.router)
api_router.include_router(ingestion.router)
api_router.include_router(cleaning.router)
api_router.include_router(anomalies.router)