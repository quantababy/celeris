
from datetime import date

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
)

from app.services.analytics_service import (
    analytics_service,
    AnalyticsUnavailable,
)


router = APIRouter(
    prefix="/analytics",
    tags=["Business Intelligence"],
)


def filters(
    sku: str | None = None,
    region: str | None = None,
    family: str | None = None,
    start: date | None = None,
    end: date | None = None,
    run_id: str | None = None,
):

    if (
        start is not None
        and end is not None
        and start > end
    ):

        raise HTTPException(
            status_code=422,
            detail="Invalid historical date range",
        )

    return {
        "sku": sku,
        "region": region,
        "family": family,
        "start": start,
        "end": end,
        "run_id": run_id,
    }


def execute(function, **kwargs):

    try:

        return function(**kwargs)

    except (
        AnalyticsUnavailable,
        FileNotFoundError,
    ) as error:

        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error

    except ValueError as error:

        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error


@router.get("/status")
def status():

    return analytics_service.status()


@router.get("/dimensions")
def dimensions(
    run_id: str | None = None,
    family: str | None = None,
    region: str | None = None,
):

    return execute(
        analytics_service.dimensions,
        run_id=run_id,
        family=family,
        region=region,
    )


@router.get("/summary")
def summary(
    params: dict = Depends(filters),
):

    return execute(
        analytics_service.summary,
        **params,
    )


@router.get("/monthly")
def monthly(
    params: dict = Depends(filters),
):

    return execute(
        analytics_service.monthly,
        **params,
    )


@router.get("/contributions")
def contributions(

    dimension: str = "Product_Family",

    limit: int = Query(
        default=20,
        ge=1,
        le=100,
    ),

    params: dict = Depends(filters),
):

    return execute(
        analytics_service.contributions,

        dimension=dimension,

        limit=limit,

        **params,
    )


@router.get("/seasonality")
def seasonality(
    params: dict = Depends(filters),
):

    return execute(
        analytics_service.seasonality,
        **params,
    )


@router.get("/growth")
def growth(
    params: dict = Depends(filters),
):

    return execute(
        analytics_service.growth,
        **params,
    )


@router.get("/outlook")
def outlook(
    run_id: str | None = None,
    sku: str | None = None,
    region: str | None = None,
    family: str | None = None,
):

    return execute(
        analytics_service.outlook,

        run_id=run_id,
        sku=sku,
        region=region,
        family=family,
    )
