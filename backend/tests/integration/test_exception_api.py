
from uuid import uuid4

import pytest

from fastapi import FastAPI

from fastapi.testclient import TestClient

from app.api.v1.routes import exceptions

from app.services.exception_service import (
    ExceptionService,
)

from app.pipeline.exceptions.source_registry import (
    ExceptionSourceIntegrityError,
)

from app.pipeline.exceptions.workflow_contracts import (
    WorkflowIntegrityError,
)

from test_exception_source_collector import (
    workspace,
)


TOKEN = "integration-test-" + "a" * 48

PREFIX = "/api/v1/exceptions"


@pytest.fixture
def api_workspace(
    workspace,
    monkeypatch,
):

    monkeypatch.setenv(

        "CELERIS_EXCEPTION_TOKEN",

        TOKEN,
    )

    monkeypatch.setenv(

        "CELERIS_EXCEPTION_ACTOR",

        "authenticated-planner",
    )

    service = ExceptionService(

        root=workspace["root"],

        collector=workspace["collector"],
    )

    monkeypatch.setattr(

        exceptions,

        "get_exception_service",

        lambda: service,
    )

    app = FastAPI()

    app.include_router(

        exceptions.router,

        prefix="/api/v1",
    )

    with TestClient(app) as client:

        yield {

            **workspace,

            "service": service,

            "client": client,

            "headers": {

                "Authorization":
                    f"Bearer {TOKEN}",
            },
        }


def get(data, path, **kwargs):

    return data["client"].get(

        PREFIX + path,

        headers=data["headers"],

        **kwargs,
    )


def post(data, path, payload):

    return data["client"].post(

        PREFIX + path,

        headers=data["headers"],

        json=payload,
    )


def publish(data, **changes):

    payload = {

        "allow_provisional": True,

        "procurement_plan_id":
            data["plan_id"],

        **changes,
    }

    response = post(

        data,

        "/run",

        payload,
    )

    assert response.status_code == 200

    return response.json()


def lifecycle_case(data):

    response = get(

        data,

        "/cases",

        params={

            "source": "lifecycle",
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 1

    return result["items"][0]


def transition(
    data,
    case,
    target,
    note=None,
):

    return post(

        data,

        f"/cases/{case['exception_id']}/transition",

        {

            "target_status": target,

            "expected_version":
                case["version"],

            "note": note,
        },
    )


@pytest.mark.parametrize(

    "path",

    [

        "/session",

        "/status",

        "/summary",

        "/cases",

        "/runs",
    ],
)
def test_authentication_required(
    api_workspace,
    path,
):

    response = api_workspace["client"].get(

        PREFIX + path
    )

    assert response.status_code == 401


def test_write_authentication_required(
    api_workspace,
):

    response = api_workspace["client"].post(

        PREFIX + "/run",

        json={
            "allow_provisional": True,
        },
    )

    assert response.status_code == 401


def test_wrong_token_rejected(api_workspace):

    response = api_workspace["client"].get(

        PREFIX + "/summary",

        headers={

            "Authorization":
                "Bearer wrong-token",
        },
    )

    assert response.status_code == 401


def test_authentication_unconfigured(
    api_workspace,
    monkeypatch,
):

    monkeypatch.delenv(
        "CELERIS_EXCEPTION_TOKEN"
    )

    response = get(
        api_workspace,
        "/status",
    )

    assert response.status_code == 503


def test_session_identity(api_workspace):

    response = get(

        api_workspace,

        "/session",
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["actor"] == (
        "authenticated-planner"
    )

    assert payload["role"] == "planner"

    assert TOKEN not in response.text

    assert response.headers[
        "cache-control"
    ] == "no-store"


def test_empty_status(api_workspace):

    response = get(

        api_workspace,

        "/status",
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload[
        "workflow_storage_available"
    ]

    assert not payload[
        "publication_available"
    ]


def test_empty_summary(api_workspace):

    response = get(

        api_workspace,

        "/summary",
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["total_cases"] == 0

    assert payload["source_coverage"] is None

    assert not payload[
        "upstream_currentness_verified"
    ]


def test_publish_all_sources(api_workspace):

    result = publish(
        api_workspace
    )

    assert result["created_cases"] == 10

    assert result["analytical_summary"][
        "collected_sources"
    ] == 6

    assert not result["production_ready"]

    assert not result["automatic_actions"]


def test_idempotent_publication(api_workspace):

    first = publish(
        api_workspace
    )

    second = publish(
        api_workspace
    )

    assert second["idempotent"]

    assert first["run_id"] == (
        second["run_id"]
    )


def test_provisional_authorization_required(
    api_workspace,
):

    response = post(

        api_workspace,

        "/run",

        {
            "allow_provisional": False,
        },
    )

    assert response.status_code == 409


def test_invalid_procurement_identifier(
    api_workspace,
):

    response = post(

        api_workspace,

        "/run",

        {

            "allow_provisional": True,

            "procurement_plan_id":
                "../invalid",
        },
    )

    assert response.status_code == 422


def test_invalid_provisional_boolean(
    api_workspace,
):

    response = post(

        api_workspace,

        "/run",

        {

            "allow_provisional": "true",
        },
    )

    assert response.status_code == 422


def test_unexpected_collection_field(
    api_workspace,
):

    response = post(

        api_workspace,

        "/run",

        {

            "allow_provisional": True,

            "automatic_actions": True,
        },
    )

    assert response.status_code == 422


def test_case_filter_and_pagination(
    api_workspace,
):

    publish(api_workspace)

    response = get(

        api_workspace,

        "/cases",

        params={

            "priority": "high",

            "limit": 2,

            "offset": 0,
        },
    )

    assert response.status_code == 200

    result = response.json()

    assert result["total"] == 3

    assert len(result["items"]) == 2

    assert result["limit"] == 2


@pytest.mark.parametrize(

    "params",

    [

        {"limit": 0},

        {"limit": 501},

        {"offset": -1},

        {"source": "unknown"},

        {"priority": "urgent"},

        {"status": "completed"},

        {"sku": "x" * 257},
    ],
)
def test_invalid_case_filters(
    api_workspace,
    params,
):

    response = get(

        api_workspace,

        "/cases",

        params=params,
    )

    assert response.status_code == 422


def test_invalid_case_identifier(api_workspace):

    response = get(

        api_workspace,

        "/cases/invalid",
    )

    assert response.status_code == 422


def test_unknown_case(api_workspace):

    response = get(

        api_workspace,

        "/cases/" + "f" * 64,
    )

    assert response.status_code == 404


def test_case_detail(api_workspace):

    publish(api_workspace)

    case = lifecycle_case(
        api_workspace
    )

    response = get(

        api_workspace,

        f"/cases/{case['exception_id']}",
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["case"][
        "status"
    ] == "open"

    assert payload["observation"][
        "signal"
    ] == "approaching_eol"

    assert payload["observation"][
        "evidence_status"
    ] == "provisional"


def test_assign_case(api_workspace):

    publish(api_workspace)

    case = lifecycle_case(
        api_workspace
    )

    response = post(

        api_workspace,

        f"/cases/{case['exception_id']}/assign",

        {

            "owner": "demand-planner",

            "expected_version":
                case["version"],
        },
    )

    assert response.status_code == 200

    assert response.json()["owner"] == (
        "demand-planner"
    )


def test_unassign_case(api_workspace):

    publish(api_workspace)

    case = lifecycle_case(
        api_workspace
    )

    path = (
        f"/cases/{case['exception_id']}/assign"
    )

    assigned = post(

        api_workspace,

        path,

        {

            "owner": "demand-planner",

            "expected_version":
                case["version"],
        },
    ).json()

    response = post(

        api_workspace,

        path,

        {

            "owner": None,

            "expected_version":
                assigned["version"],
        },
    )

    assert response.status_code == 200

    assert response.json()["owner"] is None


def test_actor_spoofing_rejected(api_workspace):

    publish(api_workspace)

    case = lifecycle_case(
        api_workspace
    )

    response = post(

        api_workspace,

        f"/cases/{case['exception_id']}/notes",

        {

            "text": "Attempted spoofing",

            "expected_version":
                case["version"],

            "actor": "system:collector",
        },
    )

    assert response.status_code == 422


def test_authenticated_audit_actor(
    api_workspace,
):

    publish(api_workspace)

    case = lifecycle_case(
        api_workspace
    )

    response = transition(

        api_workspace,

        case,

        "acknowledged",
    )

    assert response.status_code == 200

    history = get(

        api_workspace,

        f"/cases/{case['exception_id']}/history",

    ).json()

    assert history["items"][0][
        "actor"
    ] == "authenticated-planner"

    assert history["items"][0][
        "event_type"
    ] == "status_changed"


def test_stale_version_conflict(api_workspace):

    publish(api_workspace)

    case = lifecycle_case(
        api_workspace
    )

    first = transition(

        api_workspace,

        case,

        "acknowledged",
    )

    assert first.status_code == 200

    stale = transition(

        api_workspace,

        case,

        "investigating",
    )

    assert stale.status_code == 409


def test_invalid_workflow_transition(
    api_workspace,
):

    publish(api_workspace)

    case = lifecycle_case(
        api_workspace
    )

    response = transition(

        api_workspace,

        case,

        "resolved",

        "Invalid direct resolution",
    )

    assert response.status_code == 409


def test_resolution_note_required(
    api_workspace,
):

    publish(api_workspace)

    case = lifecycle_case(
        api_workspace
    )

    response = transition(

        api_workspace,

        case,

        "resolved",
    )

    assert response.status_code == 422


def test_add_note(api_workspace):

    publish(api_workspace)

    case = lifecycle_case(
        api_workspace
    )

    response = post(

        api_workspace,

        f"/cases/{case['exception_id']}/notes",

        {

            "text": "Reviewing source evidence",

            "expected_version":
                case["version"],
        },
    )

    assert response.status_code == 200

    assert response.json()["version"] == (
        case["version"] + 1
    )

    history = get(

        api_workspace,

        f"/cases/{case['exception_id']}/history",

    ).json()

    assert history["items"][0]["details"][
        "note"
    ] == "Reviewing source evidence"


def test_collection_history(api_workspace):

    result = publish(
        api_workspace
    )

    response = get(

        api_workspace,

        "/runs",
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["total"] == 1

    assert payload["items"][0][
        "run_id"
    ] == result["run_id"]


def test_observation_history(api_workspace):

    publish(api_workspace)

    publish(

        api_workspace,

        procurement_plan_id=None,
    )

    case = lifecycle_case(
        api_workspace
    )

    response = get(

        api_workspace,

        f"/cases/{case['exception_id']}/observations",

        params={"limit": 1},
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["total"] == 2

    assert len(payload["items"]) == 1


def test_verify_publication(api_workspace):

    result = publish(
        api_workspace
    )

    response = get(

        api_workspace,

        f"/runs/{result['run_id']}/verify",
    )

    assert response.status_code == 200

    payload = response.json()

    assert payload["integrity_verified"]

    assert payload["observations_verified"] == 10


def test_verify_unknown_publication(
    api_workspace,
):

    response = get(

        api_workspace,

        f"/runs/{uuid4().hex}/verify",
    )

    assert response.status_code == 404


def test_concurrent_collection_conflict(
    api_workspace,
):

    service = api_workspace[
        "service"
    ]

    service.lock.acquire()

    try:

        response = post(

            api_workspace,

            "/run",

            {

                "allow_provisional": True,

                "procurement_plan_id":
                    api_workspace["plan_id"],
            },
        )

        assert response.status_code == 409

    finally:

        service.lock.release()


def test_source_integrity_error_sanitized(
    api_workspace,
    monkeypatch,
):

    def corrupted(**kwargs):

        raise ExceptionSourceIntegrityError(
            "B:/private/source/artifact.parquet"
        )

    monkeypatch.setattr(

        api_workspace["collector"],

        "collect",

        corrupted,
    )

    response = post(

        api_workspace,

        "/run",

        {"allow_provisional": True},
    )

    assert response.status_code == 500

    assert "private/source" not in (
        response.text
    )

    assert api_workspace[
        "service"
    ].runs()["total"] == 0


def test_workflow_integrity_error_sanitized(
    api_workspace,
    monkeypatch,
):

    def corrupted(run_id):

        raise WorkflowIntegrityError(
            "Private database details"
        )

    monkeypatch.setattr(

        api_workspace["service"],

        "verify_run",

        corrupted,
    )

    response = get(

        api_workspace,

        f"/runs/{uuid4().hex}/verify",
    )

    assert response.status_code == 500

    assert "Private database" not in (
        response.text
    )


def test_authenticated_response_not_cached(
    api_workspace,
):

    response = get(

        api_workspace,

        "/cases",
    )

    assert response.status_code == 200

    assert response.headers[
        "cache-control"
    ] == "no-store"

def test_complete_exception_api_smoke(
    api_workspace,
):

    data = api_workspace

    initial = publish(data)

    assert initial["created_cases"] == 10

    repeated = publish(data)

    assert repeated["idempotent"]

    case = lifecycle_case(data)

    identifier = case["exception_id"]

    assigned = post(

        data,

        f"/cases/{identifier}/assign",

        {

            "owner": "demand-planner",

            "expected_version":
                case["version"],
        },
    )

    assert assigned.status_code == 200

    case = assigned.json()

    acknowledged = transition(

        data,

        case,

        "acknowledged",
    )

    assert acknowledged.status_code == 200

    investigating = transition(

        data,

        acknowledged.json(),

        "investigating",
    )

    assert investigating.status_code == 200

    resolved = transition(

        data,

        investigating.json(),

        "resolved",

        "Reviewed synthetic lifecycle evidence",
    )

    assert resolved.status_code == 200

    assert resolved.json()["status"] == (
        "resolved"
    )

    partial = publish(

        data,

        procurement_plan_id=None,
    )

    assert partial["observed_cases"] == 7

    assert partial[
        "recurrences_detected"
    ] == 0

    summary = get(

        data,

        "/summary",

    ).json()

    assert summary["total_cases"] == 10

    assert summary["active_cases"] == 9

    assert summary["active_high"] == 2

    assert summary[
        "latest_publication_cases"
    ] == 7

    assert summary[
        "historical_only_cases"
    ] == 3

    detail = get(

        data,

        f"/cases/{identifier}",

    ).json()

    assert detail["case"]["status"] == (
        "resolved"
    )

    assert detail["case"]["owner"] == (
        "demand-planner"
    )

    assert detail["case"][
        "observation_count"
    ] == 2

    history = get(

        data,

        f"/cases/{identifier}/history",

    ).json()

    assert history["total"] == 6

    observations = get(

        data,

        f"/cases/{identifier}/observations",

    ).json()

    assert observations["total"] == 2

    verified = get(

        data,

        f"/runs/{initial['run_id']}/verify",

    ).json()

    assert verified["integrity_verified"]

    assert verified[
        "observations_verified"
    ] == 10

    print("\nAUTHENTICATED SESSION")

    print(

        get(data, "/session").json()
    )

    print("\nPERSISTENT WORKFLOW SUMMARY")

    print(summary)

    print("\nRESOLVED EXCEPTION")

    print(detail["case"])

    print("\nAUDIT HISTORY")

    for event in reversed(
        history["items"]
    ):

        print({

            "event": event["event_type"],

            "actor": event["actor"],

            "version": event["case_version"],

            "status": event["new_status"],
        })

    print("\nPUBLICATION INTEGRITY")

    print(verified)

    print(

        "\nCOMPLETE AUTHENTICATED "
        "EXCEPTION API SMOKE PASSED"
    )


def test_exception_routes_registered_in_application():

    from app.main import app

    paths = app.openapi()["paths"]

    expected = {

        "/api/v1/exceptions/session": "get",

        "/api/v1/exceptions/status": "get",

        "/api/v1/exceptions/summary": "get",

        "/api/v1/exceptions/run": "post",

        "/api/v1/exceptions/cases": "get",

        "/api/v1/exceptions/cases/{exception_id}":
            "get",

        "/api/v1/exceptions/cases/{exception_id}/history":
            "get",

        "/api/v1/exceptions/cases/{exception_id}/observations":
            "get",

        "/api/v1/exceptions/cases/{exception_id}/transition":
            "post",

        "/api/v1/exceptions/cases/{exception_id}/assign":
            "post",

        "/api/v1/exceptions/cases/{exception_id}/notes":
            "post",

        "/api/v1/exceptions/runs": "get",

        "/api/v1/exceptions/runs/{run_id}/verify":
            "get",
    }

    for path, method in expected.items():

        assert path in paths

        assert method in paths[path]

        assert paths[path][method].get(
            "security"
        )

@pytest.mark.parametrize(

    "limit,offset",

    [

        (0, 0),

        (501, 0),

        (50, -1),
    ],
)
def test_run_query_repository_limits(
    api_workspace,
    limit,
    offset,
):

    service = api_workspace[
        "service"
    ]

    with pytest.raises(ValueError):

        service.runs(

            limit=limit,

            offset=offset,
        )


@pytest.mark.parametrize(

    "limit,offset",

    [

        (0, 0),

        (501, 0),

        (50, -1),
    ],
)
def test_observation_repository_limits(
    api_workspace,
    limit,
    offset,
):

    service = api_workspace[
        "service"
    ]

    with pytest.raises(ValueError):

        service.observations(

            "a" * 64,

            limit=limit,

            offset=offset,
        )


def test_observation_case_not_found(
    api_workspace,
):

    response = get(

        api_workspace,

        "/cases/" + "f" * 64 + "/observations",
    )

    assert response.status_code == 404


def test_database_operational_error(
    api_workspace,
    monkeypatch,
):

    import sqlite3

    def unavailable():

        raise sqlite3.OperationalError(
            "database is locked"
        )

    monkeypatch.setattr(

        api_workspace["service"],

        "summary",

        unavailable,
    )

    response = get(

        api_workspace,

        "/summary",
    )

    assert response.status_code == 503


def test_invalid_service_request(
    api_workspace,
    monkeypatch,
):

    def invalid():

        raise ValueError(
            "Internal invalid value"
        )

    monkeypatch.setattr(

        api_workspace["service"],

        "summary",

        invalid,
    )

    response = get(

        api_workspace,

        "/summary",
    )

    assert response.status_code == 422

    assert "Internal invalid" not in (
        response.text
    )


def test_unexpected_service_error(
    api_workspace,
    monkeypatch,
):

    def failed():

        raise RuntimeError(
            "Private execution details"
        )

    monkeypatch.setattr(

        api_workspace["service"],

        "summary",

        failed,
    )

    response = get(

        api_workspace,

        "/summary",
    )

    assert response.status_code == 500

    assert "Private execution" not in (
        response.text
    )


def test_unsupported_database_schema(
    tmp_path,
):

    import sqlite3

    from app.pipeline.exceptions.workflow_database import (
        ExceptionWorkflowDatabase,
    )

    path = tmp_path / "unsupported.sqlite3"

    connection = sqlite3.connect(path)

    try:

        connection.execute(
            "PRAGMA user_version = 999"
        )

        connection.commit()

    finally:

        connection.close()

    with pytest.raises(

        RuntimeError,

        match="Unsupported exception workflow schema",
    ):

        ExceptionWorkflowDatabase(path)


def test_invalid_database_timeout(tmp_path):

    from app.pipeline.exceptions.workflow_database import (
        ExceptionWorkflowDatabase,
    )

    with pytest.raises(

        ValueError,

        match="Invalid database timeout",
    ):

        ExceptionWorkflowDatabase(

            tmp_path / "workflow.sqlite3",

            busy_timeout_ms=0,
        )


def test_storage_initialization_failure(
    monkeypatch,
):

    import sqlite3

    from fastapi import HTTPException

    def unavailable():

        raise sqlite3.OperationalError(
            "Synthetic initialization failure"
        )

    monkeypatch.setattr(

        exceptions,

        "cached_exception_service",

        unavailable,
    )

    with pytest.raises(HTTPException) as error:

        exceptions.get_exception_service()

    assert error.value.status_code == 503
