
from fastapi import (
    APIRouter,
    HTTPException,
    Query,
)

from app.pipeline.simulation.contracts import (
    ScenarioRequest,
)

from app.services.scenario_service import (
    scenario_service,
    ScenarioUnavailable,
)


router = APIRouter(
    prefix="/scenarios",
    tags=["Scenario Simulation"],
)


def execute(function, **kwargs):

    try:

        return function(**kwargs)

    except ScenarioUnavailable as error:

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

    except ValueError as error:

        raise HTTPException(
            status_code=422,
            detail=str(error),
        ) from error


@router.get("/baseline")
def baseline():

    return execute(
        scenario_service.dimensions
    )


@router.post("/run")
def run_scenario(
    request: ScenarioRequest,
):

    return execute(
        scenario_service.run,
        request=request,
    )


@router.get("/{scenario_id}")
def scenario_report(
    scenario_id: str,
):

    return execute(
        scenario_service.get,
        scenario_id=scenario_id,
    )


@router.get("/{scenario_id}/results")
def scenario_results(
    scenario_id: str,

    report: str = "monthly",

    limit: int = Query(
        default=100,
        ge=1,
        le=500,
    ),

    offset: int = Query(
        default=0,
        ge=0,
    ),
):

    return execute(
        scenario_service.results,

        scenario_id=scenario_id,

        report=report,

        limit=limit,

        offset=offset,
    )
