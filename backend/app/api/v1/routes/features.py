
from datetime import date

from fastapi import (
    APIRouter,
    HTTPException,
)

from app.services.feature_service import (
    feature_service,
    FeatureBusyError,
    FeatureUnavailableError,
)


router = APIRouter(
    prefix="/features",
    tags=["Feature Engineering"],
)


def query_result(function, **kwargs):

    try:

        return function(**kwargs)

    except (
        FeatureUnavailableError,
        ValueError,
        FileNotFoundError,
    ) as error:

        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error


@router.post("/run")
def run_features():

    try:

        return feature_service.run()

    except FeatureBusyError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error


@router.get("/report")
def get_report():

    result = feature_service.latest()

    if result is None:

        raise HTTPException(
            status_code=404,
            detail="No WS3 report available",
        )

    return result


@router.get("/registry")
def get_registry(
    run_id: str | None = None,
):

    return query_result(
        feature_service.registry,
        run_id=run_id,
    )


@router.get("/driver-origins")
def get_driver_origins(
    run_id: str | None = None,
):

    return query_result(
        feature_service.driver_origins,
        run_id=run_id,
    )


@router.get("/drivers")
def get_drivers(
    origin: date | None = None,
    indicator: str | None = None,
    selected_only: bool = False,
    run_id: str | None = None,
):

    return query_result(
        feature_service.drivers,

        origin=origin,
        indicator=indicator,

        selected_only=selected_only,

        run_id=run_id,
    )
