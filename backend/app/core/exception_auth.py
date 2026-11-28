
import os
import secrets

from typing import Annotated

from fastapi import (
    Depends,
    HTTPException,
    status,
)

from fastapi.security import (
    HTTPAuthorizationCredentials,
    HTTPBearer,
)

from pydantic import (
    BaseModel,
    ConfigDict,
    TypeAdapter,
    ValidationError,
)

from app.pipeline.exceptions.workflow_contracts import (
    Actor,
)


bearer_scheme = HTTPBearer(
    auto_error=False
)

actor_validator = TypeAdapter(
    Actor
)


class ExceptionPrincipal(BaseModel):

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )

    actor: str

    role: str = "planner"

    authentication_mode: str = (
        "local_bearer"
    )


def configured_identity():

    token = os.environ.get(
        "CELERIS_EXCEPTION_TOKEN",
        "",
    )

    actor = os.environ.get(
        "CELERIS_EXCEPTION_ACTOR",
        "",
    )

    if (
        len(token) < 32

        or token != token.strip()

        or any(
            ord(character) < 33
            or ord(character) > 126
            for character in token
        )
    ):

        raise HTTPException(

            status_code=(
                status.HTTP_503_SERVICE_UNAVAILABLE
            ),

            detail=(
                "Exception authentication "
                "is not configured"
            ),
        )

    try:

        actor = actor_validator.validate_python(
            actor
        )

        if actor.casefold().startswith(
            "system:"
        ):

            raise ValueError(
                "Reserved system identity"
            )

    except (
        ValueError,
        ValidationError,
    ) as error:

        raise HTTPException(

            status_code=(
                status.HTTP_503_SERVICE_UNAVAILABLE
            ),

            detail=(
                "Exception planner identity "
                "is not configured"
            ),

        ) from error

    return token, actor


def unauthorized():

    return HTTPException(

        status_code=status.HTTP_401_UNAUTHORIZED,

        detail="Valid authentication required",

        headers={

            "WWW-Authenticate": "Bearer",
        },
    )


def require_exception_principal(

    credentials: Annotated[

        HTTPAuthorizationCredentials | None,

        Depends(bearer_scheme),

    ] = None,

):

    expected, actor = configured_identity()

    if credentials is None:

        raise unauthorized()

    if credentials.scheme.casefold() != "bearer":

        raise unauthorized()

    supplied = credentials.credentials

    if (
        not supplied

        or len(supplied) > 4096
    ):

        raise unauthorized()

    valid = secrets.compare_digest(

        supplied.encode("utf-8"),

        expected.encode("utf-8"),
    )

    if not valid:

        raise unauthorized()

    return ExceptionPrincipal(
        actor=actor
    )
