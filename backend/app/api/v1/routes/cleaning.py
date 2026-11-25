
from fastapi import APIRouter, HTTPException

from app.services.cleaning_service import (
    CleaningBusyError,
    cleaning_service,
)


router = APIRouter(
    prefix="/cleaning",
    tags=["Data Cleaning"],
)


@router.post("/run")
def run_cleaning():

    try:

        return cleaning_service.run()

    except CleaningBusyError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error


@router.get("/report")
def get_cleaning_report():

    manifest = cleaning_service.latest()

    if manifest is None:

        raise HTTPException(
            status_code=404,
            detail=(
                "No cleaning execution report exists"
            ),
        )

    return manifest
