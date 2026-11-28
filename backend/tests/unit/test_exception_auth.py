
import pytest

from fastapi import HTTPException

from fastapi.security import (
    HTTPAuthorizationCredentials,
)

from app.core.exception_auth import (
    configured_identity,
    require_exception_principal,
)


TOKEN = "test-token-" + "a" * 48


@pytest.fixture
def auth_environment(monkeypatch):

    monkeypatch.setenv(

        "CELERIS_EXCEPTION_TOKEN",

        TOKEN,
    )

    monkeypatch.setenv(

        "CELERIS_EXCEPTION_ACTOR",

        "planner-test",
    )


def credentials(
    token=TOKEN,
    scheme="Bearer",
):

    return HTTPAuthorizationCredentials(

        scheme=scheme,

        credentials=token,
    )


def test_valid_authentication(auth_environment):

    principal = require_exception_principal(
        credentials()
    )

    assert principal.actor == "planner-test"

    assert principal.role == "planner"

    assert principal.authentication_mode == (
        "local_bearer"
    )


def test_missing_token_configuration(
    auth_environment,
    monkeypatch,
):

    monkeypatch.delenv(
        "CELERIS_EXCEPTION_TOKEN"
    )

    with pytest.raises(HTTPException) as error:

        configured_identity()

    assert error.value.status_code == 503


@pytest.mark.parametrize(

    "token",

    [

        "",

        "short-token",

        " " + TOKEN,

        TOKEN + " ",

        TOKEN + "\n",

        TOKEN + "é",
    ],
)
def test_invalid_configured_token(
    auth_environment,
    monkeypatch,
    token,
):

    monkeypatch.setenv(

        "CELERIS_EXCEPTION_TOKEN",

        token,
    )

    with pytest.raises(HTTPException) as error:

        configured_identity()

    assert error.value.status_code == 503


@pytest.mark.parametrize(

    "actor",

    [

        "",

        "   ",

        "system:collector",

        "SYSTEM:ADMIN",

        "x" * 129,
    ],
)
def test_invalid_configured_actor(
    auth_environment,
    monkeypatch,
    actor,
):

    monkeypatch.setenv(

        "CELERIS_EXCEPTION_ACTOR",

        actor,
    )

    with pytest.raises(HTTPException) as error:

        configured_identity()

    assert error.value.status_code == 503


def test_missing_credentials(auth_environment):

    with pytest.raises(HTTPException) as error:

        require_exception_principal(
            None
        )

    assert error.value.status_code == 401

    assert error.value.headers[
        "WWW-Authenticate"
    ] == "Bearer"


def test_invalid_token(auth_environment):

    with pytest.raises(HTTPException) as error:

        require_exception_principal(

            credentials(
                token="incorrect"
            )
        )

    assert error.value.status_code == 401

    assert TOKEN not in str(
        error.value.detail
    )


def test_unsupported_authentication_scheme(
    auth_environment,
):

    with pytest.raises(HTTPException) as error:

        require_exception_principal(

            credentials(
                scheme="Basic"
            )
        )

    assert error.value.status_code == 401


def test_empty_supplied_token(auth_environment):

    with pytest.raises(HTTPException) as error:

        require_exception_principal(

            credentials(
                token=""
            )
        )

    assert error.value.status_code == 401


def test_oversized_supplied_token(
    auth_environment,
):

    with pytest.raises(HTTPException) as error:

        require_exception_principal(

            credentials(
                token="x" * 4097
            )
        )

    assert error.value.status_code == 401


def test_case_insensitive_bearer_scheme(
    auth_environment,
):

    principal = require_exception_principal(

        credentials(
            scheme="bearer"
        )
    )

    assert principal.actor == "planner-test"


def test_token_not_returned(auth_environment):

    principal = require_exception_principal(
        credentials()
    )

    assert TOKEN not in (
        principal.model_dump_json()
    )
