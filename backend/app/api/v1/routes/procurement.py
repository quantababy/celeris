
from fastapi import (
    APIRouter,
    HTTPException,
    Query,
)

from app.pipeline.procurement.planning_contracts import (
    ProcurementPlanRequest,
)

from app.pipeline.procurement.forecast_adapter import (
    ProcurementUnavailable,
)

from app.services.procurement_service import (
    procurement_service,
)


router = APIRouter(

    prefix="/procurement",

    tags=["Procurement Intelligence"],
)


def execute(function, **kwargs):

    try:

        return function(**kwargs)

    except ProcurementUnavailable as error:

        raise HTTPException(

            status_code=409,

            detail=str(error),

        ) from error

    except FileNotFoundError as error:

        raise HTTPException(

            status_code=404,

            detail=str(error),

        ) from error

    except RuntimeError as error:

        raise HTTPException(

            status_code=409,

            detail=str(error),

        ) from error

    except (
        ValueError,
        AssertionError,
    ) as error:

        raise HTTPException(

            status_code=422,

            detail=str(error),

        ) from error


@router.get("/baseline")
def baseline():

    return execute(

        procurement_service.dimensions
    )


@router.post("/run")
def run(
    request: ProcurementPlanRequest,
):

    return execute(

        procurement_service.run,

        request=request,
    )

@router.get("/scenarios")
def available_scenarios():

    return execute(
        procurement_service.available_scenarios
    )

@router.get("/{plan_id}")
def report(
    plan_id: str,
):

    return execute(

        procurement_service.get,

        plan_id=plan_id,
    )


@router.get("/{plan_id}/results")
def results(

    plan_id: str,

    report: str = "recommendations",

    priority: str | None = None,

    limit: int = Query(
        100,
        ge=1,
        le=500,
    ),

    offset: int = Query(
        0,
        ge=0,
    ),
):

    return execute(

        procurement_service.results,

        plan_id=plan_id,

        report=report,

        priority=priority,

        limit=limit,

        offset=offset,
    )
