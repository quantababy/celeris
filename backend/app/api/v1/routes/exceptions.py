
import logging
import sqlite3

from functools import lru_cache
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Response,
)

from app.core.exception_auth import (
    ExceptionPrincipal,
    require_exception_principal,
)

from app.schemas.exceptions import (
    ExceptionIdentifier,
    RunIdentifier,
    FilterIdentifier,
    ExceptionRunRequest,
)

from app.services.exception_service import (
    ExceptionService,
)

from app.pipeline.exceptions.contracts import (
    ExceptionStatus,
    Source,
    Priority,
)

from app.pipeline.exceptions.workflow_contracts import (
    TransitionRequest,
    AssignmentRequest,
    NoteRequest,
    WorkflowConflict,
    WorkflowNotFound,
    WorkflowIntegrityError,
)

from app.pipeline.exceptions.source_registry import (
    ExceptionSourceUnavailable,
    ExceptionSourceIntegrityError,
)


logger = logging.getLogger(__name__)

router = APIRouter(

    prefix="/exceptions",

    tags=["Exception Intelligence"],
)


@lru_cache(maxsize=1)
def cached_exception_service():

    return ExceptionService()


def get_exception_service():

    try:

        return cached_exception_service()

    except (
        sqlite3.Error,
        OSError,
        RuntimeError,
    ) as error:

        logger.exception(
            "Exception storage initialization failed"
        )

        raise HTTPException(

            status_code=503,

            detail=(
                "Exception workflow storage "
                "is unavailable"
            ),

        ) from error


def authenticated_service(

    principal: Annotated[

        ExceptionPrincipal,

        Depends(require_exception_principal),
    ],

    response: Response,

):

    response.headers[
        "Cache-Control"
    ] = "no-store"

    return get_exception_service()


PrincipalDependency = Annotated[

    ExceptionPrincipal,

    Depends(require_exception_principal),
]


ServiceDependency = Annotated[

    ExceptionService,

    Depends(authenticated_service),
]


PageLimit = Annotated[

    int,

    Query(
        ge=1,
        le=500,
    ),
]


PageOffset = Annotated[

    int,

    Query(ge=0),
]


def execute(operation, *args, **kwargs):

    try:

        return operation(
            *args,
            **kwargs,
        )

    except WorkflowNotFound as error:

        raise HTTPException(

            status_code=404,

            detail=str(error),

        ) from error

    except WorkflowConflict as error:

        raise HTTPException(

            status_code=409,

            detail=str(error),

        ) from error

    except ExceptionSourceUnavailable as error:

        raise HTTPException(

            status_code=409,

            detail=(
                "Compatible analytical sources "
                "are unavailable for collection"
            ),

        ) from error

    except (

        WorkflowIntegrityError,

        ExceptionSourceIntegrityError,

    ) as error:

        logger.exception(
            "Exception evidence integrity failure"
        )

        raise HTTPException(

            status_code=500,

            detail=(
                "Exception evidence integrity "
                "validation failed"
            ),

        ) from error

    except ValueError as error:

        logger.warning(

            "Exception request validation failed: %s",

            type(error).__name__,
        )

        raise HTTPException(

            status_code=422,

            detail="Invalid exception request",

        ) from error

    except sqlite3.OperationalError as error:

        logger.exception(
            "Exception database unavailable"
        )

        raise HTTPException(

            status_code=503,

            detail=(
                "Exception workflow storage "
                "is temporarily unavailable"
            ),

        ) from error

    except (

        sqlite3.Error,

        OSError,

        RuntimeError,

    ) as error:

        logger.exception(
            "Exception service execution failed"
        )

        raise HTTPException(

            status_code=500,

            detail="Exception service execution failed",

        ) from error


@router.get("/session")
def session(

    principal: PrincipalDependency,

    response: Response,
):

    response.headers[
        "Cache-Control"
    ] = "no-store"

    return {

        **principal.model_dump(),

        "production_ready": False,

        "automatic_actions": False,
    }


@router.get("/status")
def status(

    service: ServiceDependency,
):

    return execute(
        service.status
    )


@router.get("/summary")
def summary(

    service: ServiceDependency,
):

    return execute(
        service.summary
    )


@router.post("/run")
def run_collection(

    request: ExceptionRunRequest,

    service: ServiceDependency,
):

    return execute(

        service.run,

        allow_provisional=(
            request.allow_provisional
        ),

        procurement_plan_id=(
            request.procurement_plan_id
        ),
    )


@router.get("/cases")
def list_cases(

    service: ServiceDependency,

    status: ExceptionStatus | None = None,

    source: Source | None = None,

    priority: Priority | None = None,

    sku: FilterIdentifier | None = None,

    region: FilterIdentifier | None = None,

    limit: PageLimit = 50,

    offset: PageOffset = 0,
):

    return execute(

        service.cases,

        status=(
            status.value
            if status is not None
            else None
        ),

        source=(
            source.value
            if source is not None
            else None
        ),

        priority=(
            priority.value
            if priority is not None
            else None
        ),

        sku=sku,

        region=region,

        limit=limit,

        offset=offset,
    )


@router.get("/cases/{exception_id}")
def case_detail(

    exception_id: ExceptionIdentifier,

    service: ServiceDependency,
):

    return execute(

        service.detail,

        exception_id,
    )


@router.get("/cases/{exception_id}/history")
def case_history(

    exception_id: ExceptionIdentifier,

    service: ServiceDependency,

    limit: PageLimit = 100,

    offset: PageOffset = 0,
):

    return execute(

        service.history,

        exception_id,

        limit=limit,

        offset=offset,
    )


@router.get("/cases/{exception_id}/observations")
def case_observations(

    exception_id: ExceptionIdentifier,

    service: ServiceDependency,

    limit: PageLimit = 50,

    offset: PageOffset = 0,
):

    return execute(

        service.observations,

        exception_id,

        limit=limit,

        offset=offset,
    )


@router.post("/cases/{exception_id}/transition")
def transition_case(

    exception_id: ExceptionIdentifier,

    request: TransitionRequest,

    principal: PrincipalDependency,

    service: ServiceDependency,
):

    return execute(

        service.transition,

        exception_id,

        request,

        actor=principal.actor,
    )


@router.post("/cases/{exception_id}/assign")
def assign_case(

    exception_id: ExceptionIdentifier,

    request: AssignmentRequest,

    principal: PrincipalDependency,

    service: ServiceDependency,
):

    return execute(

        service.assign,

        exception_id,

        request,

        actor=principal.actor,
    )


@router.post("/cases/{exception_id}/notes")
def add_case_note(

    exception_id: ExceptionIdentifier,

    request: NoteRequest,

    principal: PrincipalDependency,

    service: ServiceDependency,
):

    return execute(

        service.note,

        exception_id,

        request,

        actor=principal.actor,
    )


@router.get("/runs")
def collection_history(

    service: ServiceDependency,

    limit: PageLimit = 50,

    offset: PageOffset = 0,
):

    return execute(

        service.runs,

        limit=limit,

        offset=offset,
    )


@router.get("/runs/{run_id}/verify")
def verify_collection(

    run_id: RunIdentifier,

    service: ServiceDependency,
):

    return execute(

        service.verify_run,

        run_id,
    )
