
from datetime import date

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
)

from app.services.forecast_service import (
    forecast_service,
)


router = APIRouter(
    prefix="/forecasts",

    tags=["Forecasting"],
)


def execute_query(function, **kwargs):

    try:

        return function(**kwargs)

    except (
        ValueError,
        FileNotFoundError,
    ) as error:

        raise HTTPException(

            status_code=409,

            detail=str(error),

        ) from error


@router.post("/run")
def run_forecast(
    allow_provisional: bool = False,
):

    try:

        return forecast_service.run(
            allow_provisional=allow_provisional,
        )

    except RuntimeError as error:

        raise HTTPException(

            status_code=409,

            detail=str(error),

        ) from error


@router.get("/report")
def forecast_report():

    result = forecast_service.latest()

    if result is None:

        raise HTTPException(

            status_code=404,

            detail="No forecast run available",
        )

    return result


@router.get("/records")
def forecast_records(

    limit: int = Query(
        default=50,
        ge=1,
        le=200,
    ),

    offset: int = Query(
        default=0,
        ge=0,
    ),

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

            detail="Invalid date range",
        )

    return execute_query(

        forecast_service.forecasts,

        limit=limit,

        offset=offset,

        sku=sku,

        region=region,

        family=family,

        start=start,

        end=end,

        run_id=run_id,
    )


@router.get("/series")
def forecast_series(

    sku: str | None = None,

    region: str | None = None,

    family: str | None = None,

    run_id: str | None = None,
):

    return execute_query(

        forecast_service.series,

        sku=sku,

        region=region,

        family=family,

        run_id=run_id,
    )


@router.get("/hierarchy")
def forecast_hierarchy(

    level: str = "portfolio",

    run_id: str | None = None,
):

    return execute_query(

        forecast_service.hierarchy,

        level=level,

        run_id=run_id,
    )


@router.get("/metrics")
def forecast_metrics(

    level: str = "holdout",

    run_id: str | None = None,
):

    return execute_query(

        forecast_service.metrics,

        level=level,

        run_id=run_id,
    )


@router.get("/dimensions")
def forecast_dimensions(

    run_id: str | None = None,
):

    return execute_query(

        forecast_service.dimensions,

        run_id=run_id,
    )
