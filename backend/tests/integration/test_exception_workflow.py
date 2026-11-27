
import sqlite3

from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from app.pipeline.exceptions.engine import (
    ExceptionEngine,
)

from app.pipeline.exceptions.workflow_database import (
    ExceptionWorkflowDatabase,
)

from app.pipeline.exceptions.workflow_service import (
    ExceptionWorkflowService,
)

from app.pipeline.exceptions.workflow_contracts import (
    WorkflowConflict,
    WorkflowNotFound,
    WorkflowIntegrityError,
)


def collection(
    run_id="source-a",
    signal="approaching_eol",
):

    output = ExceptionEngine().run([{

        "source": "lifecycle",

        "signal": signal,

        "title": "Lifecycle review",

        "description":
            "Synthetic lifecycle evidence",

        "scope": {

            "sku": "A",

            "region": "India",
        },

        "severity": "high",

        "evidence": [{

            "source": "lifecycle",

            "run_id": run_id,

            "artifact":
                "lifecycle/review_queue.parquet",

            "artifact_sha256": "a" * 64,

            "record_reference": "A:India",

            "status": "provisional",

            "provisional": True,
        }],

        "recommended_review":
            "Inspect lifecycle evidence",
    }])

    return {

        **output,

        "production_ready": False,

        "automatic_actions": False,
    }


@pytest.fixture
def workspace(tmp_path):

    database = ExceptionWorkflowDatabase(

        tmp_path / "workflow.sqlite3"
    )

    service = ExceptionWorkflowService(

        database=database,
    )

    payload = collection()

    identifier = payload[
        "exceptions"
    ][0]["exception_id"]

    run_id = uuid4().hex

    result = service.ingest(

        run_id,

        payload,
    )

    return {

        "database": database,

        "service": service,

        "payload": payload,

        "exception_id": identifier,

        "run_id": run_id,

        "result": result,
    }


def current(workspace):

    return workspace["service"].get(

        workspace["exception_id"]

    )["case"]


def transition(
    workspace,
    target,
    note=None,
):

    return workspace["service"].transition(

        workspace["exception_id"],

        {

            "target_status": target,

            "expected_version":
                current(workspace)["version"],

            "note": note,
        },

        actor="planner-test",
    )


def resolve(workspace):

    transition(
        workspace,
        "acknowledged",
    )

    transition(
        workspace,
        "investigating",
    )

    return transition(

        workspace,

        "resolved",

        "Lifecycle metadata reviewed",
    )


def test_initial_case_created(workspace):

    case = current(workspace)

    assert case["status"] == "open"

    assert case["version"] == 1

    assert case["observation_count"] == 1

    assert workspace["result"][
        "created_cases"
    ] == 1


def test_database_restart_persistence(
    workspace,
):

    service = ExceptionWorkflowService(

        database=ExceptionWorkflowDatabase(

            workspace["database"].path
        )
    )

    case = service.get(

        workspace["exception_id"]

    )["case"]

    assert case["status"] == "open"


def test_idempotent_collection(workspace):

    result = workspace["service"].ingest(

        workspace["run_id"],

        workspace["payload"],
    )

    assert result["idempotent"]

    assert current(workspace)[
        "observation_count"
    ] == 1


def test_run_identity_conflict(workspace):

    payload = deepcopy(
        workspace["payload"]
    )

    payload["exceptions"][0][
        "description"
    ] = "Changed evidence"

    with pytest.raises(
        WorkflowIntegrityError
    ):

        workspace["service"].ingest(

            workspace["run_id"],

            payload,
        )


def test_repeated_observation_preserves_state(
    workspace,
):

    transition(

        workspace,

        "acknowledged",
    )

    workspace["service"].ingest(

        uuid4().hex,

        collection(run_id="source-b"),
    )

    case = current(workspace)

    assert case["status"] == (
        "acknowledged"
    )

    assert case["observation_count"] == 2

    assert case["version"] == 3


def test_full_resolution_workflow(workspace):

    case = resolve(workspace)

    assert case["status"] == "resolved"

    assert case["version"] == 4


def test_stale_version_rejected(workspace):

    transition(

        workspace,

        "acknowledged",
    )

    with pytest.raises(WorkflowConflict):

        workspace["service"].transition(

            workspace["exception_id"],

            {

                "target_status":
                    "investigating",

                "expected_version": 1,
            },

            actor="planner-test",
        )


def test_assignment(workspace):

    result = workspace["service"].assign(

        workspace["exception_id"],

        {

            "owner": "supply-planner",

            "expected_version": 1,
        },

        actor="planner-test",
    )

    assert result["owner"] == (
        "supply-planner"
    )

    assert result["version"] == 2


def test_assignment_survives_collection(
    workspace,
):

    workspace["service"].assign(

        workspace["exception_id"],

        {

            "owner": "supply-planner",

            "expected_version": 1,
        },

        actor="planner-test",
    )

    workspace["service"].ingest(

        uuid4().hex,

        collection(run_id="source-b"),
    )

    assert current(workspace)[
        "owner"
    ] == "supply-planner"


def test_note_persistence(workspace):

    result = workspace["service"].note(

        workspace["exception_id"],

        {

            "text":
                "Awaiting source confirmation",

            "expected_version": 1,
        },

        actor="planner-test",
    )

    assert result["version"] == 2

    with workspace[
        "database"
    ].transaction() as connection:

        note = connection.execute(

            """
            SELECT text
            FROM exception_notes
            """

        ).fetchone()

    assert note["text"] == (
        "Awaiting source confirmation"
    )


def test_resolved_case_reappearance(workspace):

    resolve(workspace)

    result = workspace["service"].ingest(

        uuid4().hex,

        collection(run_id="source-b"),
    )

    assert result[
        "recurrences_detected"
    ] == 1

    case = current(workspace)

    assert case["status"] == "resolved"

    assert case["recurrence_pending"] == 1


def test_recurrence_not_duplicated(workspace):

    resolve(workspace)

    first = workspace["service"].ingest(

        uuid4().hex,

        collection(run_id="source-b"),
    )

    second = workspace["service"].ingest(

        uuid4().hex,

        collection(run_id="source-c"),
    )

    assert first[
        "recurrences_detected"
    ] == 1

    assert second[
        "recurrences_detected"
    ] == 0


def test_manual_reopen(workspace):

    resolve(workspace)

    workspace["service"].ingest(

        uuid4().hex,

        collection(run_id="source-b"),
    )

    result = transition(

        workspace,

        "open",

        "New analytical observation requires review",
    )

    assert result["status"] == "open"

    assert result[
        "recurrence_pending"
    ] == 0


def test_missing_exception_not_auto_resolved(
    workspace,
):

    empty = ExceptionEngine().run([])

    empty.update({

        "production_ready": False,

        "automatic_actions": False,
    })

    workspace["service"].ingest(

        uuid4().hex,

        empty,
    )

    assert current(workspace)[
        "status"
    ] == "open"


def test_evidence_not_modified_by_resolution(
    workspace,
):

    service = workspace["service"]

    identifier = workspace["exception_id"]

    before = service.get(
        identifier
    )["observation"]

    resolve(workspace)

    after = service.get(
        identifier
    )["observation"]

    assert before == after


@pytest.mark.parametrize(

    "table",

    [

        "exception_runs",

        "exception_observations",

        "exception_events",
    ],
)
def test_immutable_evidence_delete_rejected(
    workspace,
    table,
):

    with pytest.raises(
        sqlite3.IntegrityError
    ):

        with workspace[
            "database"
        ].transaction(write=True) as connection:

            connection.execute(
                f"DELETE FROM {table}"
            )


def test_immutable_note_delete_rejected(
    workspace,
):

    workspace["service"].note(

        workspace["exception_id"],

        {

            "text": "Evidence reviewed",

            "expected_version": 1,
        },

        actor="planner-test",
    )

    with pytest.raises(
        sqlite3.IntegrityError
    ):

        with workspace[
            "database"
        ].transaction(write=True) as connection:

            connection.execute(

                "DELETE FROM exception_notes"
            )


def test_case_not_found(workspace):

    with pytest.raises(WorkflowNotFound):

        workspace["service"].get(
            "missing-case"
        )


def test_case_filter(workspace):

    result = workspace["service"].list_cases(

        status="open",

        sku="A",

        region="India",
    )

    assert result["total"] == 1

    result = workspace["service"].list_cases(

        status="resolved",
    )

    assert result["total"] == 0


def test_pagination_validation(workspace):

    with pytest.raises(ValueError):

        workspace["service"].list_cases(
            limit=501
        )


def test_reserved_actor_rejected(workspace):

    with pytest.raises(ValueError):

        workspace["service"].note(

            workspace["exception_id"],

            {

                "text": "Forged system message",

                "expected_version": 1,
            },

            actor="system:collector",
        )


def test_duplicate_collection_identity(
    workspace,
):

    payload = deepcopy(
        workspace["payload"]
    )

    payload["exceptions"].append(

        payload["exceptions"][0]
    )

    with pytest.raises(
        WorkflowIntegrityError
    ):

        workspace["service"].ingest(

            uuid4().hex,

            payload,
        )


def test_collection_transaction_rollback(
    workspace,
    monkeypatch,
):

    service = workspace["service"]

    original = (
        service.repository.add_event
    )

    def failing_event(*args, **kwargs):

        original(*args, **kwargs)

        raise RuntimeError(
            "Synthetic transaction failure"
        )

    monkeypatch.setattr(

        service.repository,

        "add_event",

        failing_event,
    )

    identifier = uuid4().hex

    with pytest.raises(RuntimeError):

        service.ingest(

            identifier,

            collection(run_id="source-b"),
        )

    assert current(workspace)[
        "observation_count"
    ] == 1

    with workspace[
        "database"
    ].transaction() as connection:

        row = connection.execute(

            """
            SELECT run_id
            FROM exception_runs
            WHERE run_id = ?
            """,

            (identifier,),

        ).fetchone()

    assert row is None


def test_concurrent_case_modification(
    workspace,
):

    service = workspace["service"]

    identifier = workspace[
        "exception_id"
    ]

    def assign(owner):

        try:

            service.assign(

                identifier,

                {

                    "owner": owner,

                    "expected_version": 1,
                },

                actor="planner-test",
            )

            return "success"

        except WorkflowConflict:

            return "conflict"

    with ThreadPoolExecutor(
        max_workers=2
    ) as pool:

        results = list(

            pool.map(

                assign,

                [
                    "planner-a",
                    "planner-b",
                ],
            )
        )

    assert sorted(results) == [

        "conflict",

        "success",
    ]

    assert current(workspace)[
        "version"
    ] == 2


def test_workflow_smoke(workspace):

    service = workspace["service"]

    identifier = workspace[
        "exception_id"
    ]

    service.assign(

        identifier,

        {

            "owner": "demand-planner",

            "expected_version": 1,
        },

        actor="planner-test",
    )

    resolve(workspace)

    result = service.ingest(

        uuid4().hex,

        collection(
            run_id="source-b"
        ),
    )

    assert result[
        "recurrences_detected"
    ] == 1

    transition(

        workspace,

        "open",

        "New analytical observation",
    )

    case = current(workspace)

    assert case["status"] == "open"

    assert case["version"] == 7

    assert case["observation_count"] == 2

    assert case["recurrence_pending"] == 0

    history = service.history(
        identifier
    )

    assert history["total"] == 8

    print("\nPERSISTENT EXCEPTION CASE")

    print(case)

    print("\nAUDIT HISTORY")

    for item in reversed(
        history["items"]
    ):

        print({

            "event": item["event_type"],

            "actor": item["actor"],

            "previous_status":
                item["previous_status"],

            "new_status":
                item["new_status"],

            "version":
                item["case_version"],
        })

    print(
        "\nPERSISTENT WORKFLOW SMOKE PASSED"
    )
