
from copy import deepcopy
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest

from app.services.exception_service import (
    ExceptionService,
)

from app.pipeline.exceptions.publication import (
    prepare_publication,
)

from app.pipeline.exceptions.workflow_contracts import (
    WorkflowConflict,
    WorkflowNotFound,
)

from app.pipeline.exceptions.source_registry import (
    ExceptionSourceUnavailable,
)

# Reuse the existing six-source integration fixture.
from test_exception_source_collector import (
    workspace,
)


@pytest.fixture
def service_workspace(workspace):

    service = ExceptionService(

        root=workspace["root"],

        collector=workspace["collector"],
    )

    return {

        **workspace,

        "service": service,
    }


def run(data, **changes):

    arguments = {

        "allow_provisional": True,

        "procurement_plan_id":
            data["plan_id"],

        **changes,
    }

    return data["service"].run(
        **arguments
    )


def lifecycle_case(data):

    result = data["service"].cases(

        source="lifecycle"
    )

    assert result["total"] == 1

    return result["items"][0]


def transition(
    data,
    identifier,
    target,
    note=None,
):

    service = data["service"]

    case = service.detail(
        identifier
    )["case"]

    return service.transition(

        identifier,

        {

            "target_status": target,

            "expected_version":
                case["version"],

            "note": note,
        },

        actor="planner-test",
    )


def resolve(data, identifier):

    transition(

        data,

        identifier,

        "acknowledged",
    )

    transition(

        data,

        identifier,

        "investigating",
    )

    return transition(

        data,

        identifier,

        "resolved",

        "Synthetic evidence reviewed",
    )


def test_empty_workflow_summary(
    service_workspace,
):

    service = service_workspace["service"]

    summary = service.summary()

    assert summary["total_cases"] == 0

    assert not summary[
        "publication_available"
    ]

    assert summary["source_coverage"] is None


def test_publish_all_six_sources(
    service_workspace,
):

    data = service_workspace

    result = run(data)

    assert result["created_cases"] == 10

    assert not result["idempotent"]

    assert result["analytical_summary"][
        "collected_sources"
    ] == 6

    summary = data["service"].summary()

    assert summary["total_cases"] == 10

    assert summary["active_cases"] == 10

    assert summary["active_high"] == 3

    assert summary["latest_publication_cases"] == 10


def test_repeated_collection_is_idempotent(
    service_workspace,
):

    data = service_workspace

    first = run(data)

    second = run(data)

    assert second["idempotent"]

    assert first["run_id"] == (
        second["run_id"]
    )

    assert data["service"].runs()[
        "total"
    ] == 1

    assert lifecycle_case(data)[
        "observation_count"
    ] == 1


def test_resolved_case_unchanged_refresh(
    service_workspace,
):

    data = service_workspace

    run(data)

    identifier = lifecycle_case(data)[
        "exception_id"
    ]

    resolve(data, identifier)

    result = run(data)

    assert result["idempotent"]

    assert result[
        "recurrences_detected"
    ] == 0

    case = lifecycle_case(data)

    assert case["status"] == "resolved"

    assert case["recurrence_pending"] == 0

    assert case["observation_count"] == 1


def test_unrelated_source_change_no_recurrence(
    service_workspace,
):

    data = service_workspace

    run(data)

    identifier = lifecycle_case(data)[
        "exception_id"
    ]

    resolve(data, identifier)

    result = run(

        data,

        procurement_plan_id=None,
    )

    assert not result["idempotent"]

    assert result[
        "recurrences_detected"
    ] == 0

    case = lifecycle_case(data)

    assert case["status"] == "resolved"

    assert case["recurrence_pending"] == 0

    assert case["observation_count"] == 2


def test_partial_collection_preserves_cases(
    service_workspace,
):

    data = service_workspace

    run(data)

    result = run(

        data,

        procurement_plan_id=None,
    )

    summary = data["service"].summary()

    assert summary["total_cases"] == 10

    assert summary["latest_publication_cases"] == 7

    assert summary["historical_only_cases"] == 3

    assert summary["active_cases"] == 10

    assert result["coverage_gaps"]


def test_publication_integrity(
    service_workspace,
):

    data = service_workspace

    result = run(data)

    verified = data["service"].verify_run(

        result["run_id"]
    )

    assert verified[
        "integrity_verified"
    ]

    assert verified[
        "observations_verified"
    ] == 10


def test_run_not_found(
    service_workspace,
):

    with pytest.raises(WorkflowNotFound):

        service_workspace[
            "service"
        ].verify_run(
            uuid4().hex
        )


def test_observation_history(
    service_workspace,
):

    data = service_workspace

    run(data)

    run(

        data,

        procurement_plan_id=None,
    )

    identifier = lifecycle_case(data)[
        "exception_id"
    ]

    records = data["service"].observations(

        identifier,

        limit=1,
    )

    assert records["total"] == 2

    assert len(records["items"]) == 1

    assert records["items"][0][
        "observation"
    ]["signal"] == "approaching_eol"


def test_collection_failure_not_persisted(
    service_workspace,
    monkeypatch,
):

    data = service_workspace

    def unavailable(**kwargs):

        raise ExceptionSourceUnavailable(
            "Synthetic unavailable source"
        )

    monkeypatch.setattr(

        data["collector"],

        "collect",

        unavailable,
    )

    with pytest.raises(
        ExceptionSourceUnavailable
    ):

        run(data)

    assert data["service"].runs()[
        "total"
    ] == 0

    assert not data["service"].status()[
        "collection_running"
    ]


def test_concurrent_collection_gate(
    service_workspace,
):

    service = service_workspace["service"]

    service.lock.acquire()

    try:

        with pytest.raises(WorkflowConflict):

            run(service_workspace)

    finally:

        service.lock.release()


def test_older_publication_rejected(
    service_workspace,
):

    data = service_workspace

    collector = data["collector"]

    first = collector.collect(

        allow_provisional=True,

        procurement_plan_id=data["plan_id"],
    )

    second = deepcopy(first)

    first["started_at"] = (
        "2026-11-27T10:00:00+00:00"
    )

    first["finished_at"] = (
        "2026-11-27T10:00:01+00:00"
    )

    second["started_at"] = (
        "2026-11-27T09:00:00+00:00"
    )

    second["finished_at"] = (
        "2026-11-27T09:00:01+00:00"
    )

    second["exceptions"][0][
        "description"
    ] = "Older changed evidence"

    workflow = data["service"].workflow

    workflow.ingest(

        uuid4().hex,

        prepare_publication(first),
    )

    with pytest.raises(

        WorkflowConflict,

        match="Older or ambiguous",
    ):

        workflow.ingest(

            uuid4().hex,

            prepare_publication(second),
        )

    assert data["service"].runs()[
        "total"
    ] == 1


def test_concurrent_duplicate_publication(
    service_workspace,
):

    data = service_workspace

    collection = prepare_publication(

        data["collector"].collect(

            allow_provisional=True,

            procurement_plan_id=data["plan_id"],
        )
    )

    def publish(_):

        return data["service"].workflow.ingest(

            uuid4().hex,

            collection,
        )

    with ThreadPoolExecutor(
        max_workers=2
    ) as pool:

        results = list(

            pool.map(
                publish,
                range(2),
            )
        )

    assert sum(

        item["idempotent"]

        for item in results

    ) == 1

    assert results[0]["run_id"] == (
        results[1]["run_id"]
    )

    assert data["service"].runs()[
        "total"
    ] == 1


def test_service_restart_persistence(
    service_workspace,
):

    data = service_workspace

    result = run(data)

    restarted = ExceptionService(

        root=data["root"],

        collector=data["collector"],
    )

    assert restarted.status()[
        "latest_publication_id"
    ] == result["run_id"]

    assert restarted.summary()[
        "total_cases"
    ] == 10


def test_complete_exception_service_smoke(
    service_workspace,
):

    data = service_workspace

    initial = run(data)

    repeated = run(data)

    assert repeated["idempotent"]

    identifier = lifecycle_case(data)[
        "exception_id"
    ]

    resolve(data, identifier)

    partial = run(

        data,

        procurement_plan_id=None,
    )

    assert partial[
        "recurrences_detected"
    ] == 0

    service = data["service"]

    summary = service.summary()

    assert summary["total_cases"] == 10

    assert summary["active_cases"] == 9

    assert summary["status_counts"][
        "resolved"
    ] == 1

    assert summary["latest_publication_cases"] == 7

    assert summary["historical_only_cases"] == 3

    assert service.runs()["total"] == 2

    print("\nINITIAL PUBLICATION")

    print(initial)

    print("\nUNCHANGED COLLECTION")

    print(repeated)

    print("\nPARTIAL PUBLICATION")

    print(partial)

    print("\nPERSISTENT WORKFLOW SUMMARY")

    print(summary)

    print("\nSTORED RUN INTEGRITY")

    print(

        service.verify_run(

            initial["run_id"]
        )
    )

    print(

        service.verify_run(

            partial["run_id"]
        )
    )

    print(

        "\nCOMPLETE EXCEPTION SERVICE SMOKE PASSED"
    )

def test_changed_resolved_evidence_flags_recurrence(
    service_workspace,
):

    from datetime import timedelta

    from app.pipeline.exceptions.publication import (
        parse_timestamp,
    )

    data = service_workspace

    service = data["service"]

    run(data)

    identifier = lifecycle_case(data)[
        "exception_id"
    ]

    resolve(data, identifier)

    collection = data["collector"].collect(

        allow_provisional=True,

        procurement_plan_id=data["plan_id"],
    )

    previous = service.queries.latest()[
        "metadata"
    ]["publication"]

    started = parse_timestamp(

        previous["collection_finished_at"]

    ) + timedelta(seconds=1)

    collection["started_at"] = (
        started.isoformat()
    )

    collection["finished_at"] = (

        started + timedelta(seconds=1)

    ).isoformat()

    for item in collection["exceptions"]:

        if item["exception_id"] == identifier:

            item["description"] += (
                " Additional synthetic review evidence."
            )

    result = service.workflow.ingest(

        uuid4().hex,

        prepare_publication(collection),
    )

    assert result["recurrences_detected"] == 1

    case = lifecycle_case(data)

    assert case["status"] == "resolved"

    assert case["recurrence_pending"] == 1


def test_stored_observation_tampering_detected(
    service_workspace,
):

    from app.pipeline.exceptions.workflow_contracts import (
        WorkflowIntegrityError,
    )

    data = service_workspace

    service = data["service"]

    result = run(data)

    # Simulate privileged storage tampering in the
    # isolated temporary test database only.

    with service.database.transaction(
        write=True
    ) as connection:

        connection.execute(

            """
            DROP TRIGGER immutable_observations_update
            """
        )

        connection.execute(

            """
            UPDATE exception_observations
            SET payload_json = '{}'
            WHERE run_id = ?
            """,

            (result["run_id"],),
        )

    with pytest.raises(
        WorkflowIntegrityError
    ):

        service.verify_run(
            result["run_id"]
        )
