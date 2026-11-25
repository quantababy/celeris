
from fastapi import APIRouter, HTTPException

from app.schemas.ingestion import IngestionReport
from app.services.ingestion_service import (
    PipelineBusyError,
    ingestion_service,
)


router = APIRouter(
    prefix="/ingestion",
    tags=["Data Ingestion"],
)


@router.post(
    "/run",
    response_model=IngestionReport,
)
def run_ingestion():

    try:
        return ingestion_service.run()

    except PipelineBusyError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error


@router.get(
    "/report",
    response_model=IngestionReport,
)
def get_ingestion_report():

    report = ingestion_service.get_latest_report()

    if report is None:
        raise HTTPException(
            status_code=404,
            detail=(
                "No ingestion report exists. "
                "Run ingestion first."
            ),
        )

    return report
