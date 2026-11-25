from datetime import date

from fastapi import (
    APIRouter,
    HTTPException,
    Query,
)

from app.services.anomaly_service import (
    anomaly_service,
    AnomalyBusyError,
    AnomalyUnavailableError,
)


router = APIRouter(
    prefix="/anomalies",
    tags=["Demand Intelligence"],
)


def query_result(function, **kwargs):

    try:

        return function(**kwargs)

    except AnomalyUnavailableError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error

    except (ValueError, FileNotFoundError) as error:

        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error


def validate_dates(start, end):

    if start and end and start > end:

        raise HTTPException(
            status_code=422,
            detail="Invalid date range",
        )


@router.post("/run")
def run_anomalies():

    try:

        return anomaly_service.run()

    except AnomalyBusyError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error),
        ) from error


@router.get("/report")
def get_report():

    report = anomaly_service.latest()

    if report is None:

        raise HTTPException(
            status_code=404,
            detail="No WS2 report exists",
        )

    return report


@router.get("/register")
def get_register(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    sku: str | None = None,
    region: str | None = None,
    anomaly: str | None = None,
    start: date | None = None,
    end: date | None = None,
    run_id: str | None = None,
):

    validate_dates(start, end)

    return query_result(
        anomaly_service.register,
        limit=limit,
        offset=offset,
        sku=sku,
        region=region,
        anomaly=anomaly,
        start=start,
        end=end,
        run_id=run_id,
    )


@router.get("/quality")
def get_quality(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    run_id: str | None = None,
):

    return query_result(
        anomaly_service.quality,
        limit=limit,
        offset=offset,
        run_id=run_id,
    )


@router.get("/demand-series")
def get_demand_series(
    sku: str | None = None,
    region: str | None = None,
    start: date | None = None,
    end: date | None = None,
    run_id: str | None = None,
):

    validate_dates(start, end)

    return query_result(
        anomaly_service.demand_series,
        sku=sku,
        region=region,
        start=start,
        end=end,
        run_id=run_id,
    )


@router.get("/dimensions")
def get_dimensions(
    run_id: str | None = None,
):

    return query_result(
        anomaly_service.dimensions,
        run_id=run_id,
    )