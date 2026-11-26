
from fastapi import (
    APIRouter,
    Query,
)

from app.api.v1.routes.scenarios import (
    execute,
)

from app.pipeline.simulation.macro_contracts import (
    MacroScenarioRequest,
)

from app.services.macro_scenario_service import (
    macro_scenario_service,
)


router = APIRouter(

    prefix="/macro-scenarios",

    tags=["Macroeconomic Simulation"],
)


@router.get("/baseline")
def baseline():

    return execute(
        macro_scenario_service.dimensions
    )


@router.post("/run")
def run(
    request: MacroScenarioRequest,
):

    return execute(

        macro_scenario_service.run,

        request=request,
    )


@router.get("/{scenario_id}")
def report(
    scenario_id: str,
):

    return execute(

        macro_scenario_service.get,

        scenario_id=scenario_id,
    )


@router.get("/{scenario_id}/results")
def results(

    scenario_id: str,

    report: str = "monthly",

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

        macro_scenario_service.results,

        scenario_id=scenario_id,

        report=report,

        limit=limit,

        offset=offset,
    )
