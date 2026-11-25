
from fastapi import APIRouter

from app.api.v1.routes import (
    system,
    ingestion,
)


api_router = APIRouter()

api_router.include_router(system.router)
api_router.include_router(ingestion.router)
