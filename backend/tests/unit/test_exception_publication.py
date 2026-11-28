
from copy import deepcopy

import pytest

from app.pipeline.exceptions.engine import (
    ExceptionEngine,
)

from app.pipeline.exceptions.publication import (
    prepare_publication,
    content_fingerprint,
    parse_timestamp,
)

from app.pipeline.exceptions.workflow_contracts import (
    WorkflowIntegrityError,
)


def make_collection():

    result = ExceptionEngine().run([{

        "source": "lifecycle",

        "signal": "approaching_eol",

        "title": "Approaching EOL",

        "description":
            "Synthetic product review",

        "scope": {

            "sku": "A",

            "region": "India",
        },

        "severity": "high",

        "evidence": [{

            "source": "lifecycle",

            "run_id": "product-a",

            "artifact":
                "lifecycle/review_queue.parquet",

            "artifact_sha256": "a" * 64,

            "record_reference": "A:India",

            "status": "provisional",

            "provisional": True,
        }],

        "recommended_review":
            "Inspect lifecycle metadata",
    }])

    result.update({

        "source_coverage": [{

            "source": "lifecycle",

            "status": "collected",

            "run_id": "product-a",
        }],

        "coverage_gaps": [],

        "source_inventory": [{

            "source": "lifecycle",

            "run_id": "product-a",

            "artifact":
                "lifecycle/review_queue.parquet",

            "sha256": "a" * 64,

            "integrity_verified_at_read": True,
        }],

        "configuration_inventory": {},

        "configuration_fingerprint": {

            "sha256": "b" * 64,
        },

        "source_snapshot": {},

        "started_at":
            "2026-11-27T10:00:00+00:00",

        "finished_at":
            "2026-11-27T10:00:01+00:00",

        "duration_seconds": 1.0,

        "production_ready": False,

        "automatic_actions": False,
    })

    return result


def test_valid_publication():

    result = prepare_publication(
        make_collection()
    )

    assert len(

        result["publication"][
            "content_sha256"
        ]

    ) == 64


def test_collection_timing_excluded():

    first = make_collection()

    second = deepcopy(first)

    second.update({

        "started_at":
            "2026-11-27T11:00:00+00:00",

        "finished_at":
            "2026-11-27T11:00:02+00:00",

        "duration_seconds": 2.0,
    })

    assert content_fingerprint(first) == (
        content_fingerprint(second)
    )


def test_changed_evidence_changes_fingerprint():

    first = make_collection()

    second = deepcopy(first)

    second["exceptions"][0][
        "description"
    ] = "Changed evidence description"

    assert content_fingerprint(first) != (
        content_fingerprint(second)
    )


def test_publication_does_not_modify_input():

    collection = make_collection()

    original = deepcopy(collection)

    prepare_publication(collection)

    assert collection == original


@pytest.mark.parametrize(

    "field",

    [

        "source_snapshot",

        "source_inventory",

        "source_coverage",

        "configuration_fingerprint",

        "started_at",

        "finished_at",
    ],
)
def test_missing_provenance(field):

    collection = make_collection()

    del collection[field]

    with pytest.raises(
        WorkflowIntegrityError
    ):

        prepare_publication(collection)


@pytest.mark.parametrize(

    "field",

    [
        "exception_id",
        "group_id",
    ],
)
def test_forged_identity_rejected(field):

    collection = make_collection()

    collection["exceptions"][0][field] = (
        "f" * 64
    )

    with pytest.raises(
        WorkflowIntegrityError
    ):

        prepare_publication(collection)


def test_unregistered_evidence():

    collection = make_collection()

    collection["source_inventory"] = []

    with pytest.raises(
        WorkflowIntegrityError
    ):

        prepare_publication(collection)


def test_unverified_inventory_rejected():

    collection = make_collection()

    collection["source_inventory"][0][
        "integrity_verified_at_read"
    ] = False

    with pytest.raises(
        WorkflowIntegrityError
    ):

        prepare_publication(collection)


def test_unavailable_source_rejected():

    collection = make_collection()

    collection["source_coverage"][0][
        "status"
    ] = "unavailable"

    with pytest.raises(
        WorkflowIntegrityError
    ):

        prepare_publication(collection)


def test_invalid_chronology():

    collection = make_collection()

    collection["finished_at"] = (
        "2026-11-26T10:00:00+00:00"
    )

    with pytest.raises(
        WorkflowIntegrityError
    ):

        prepare_publication(collection)


@pytest.mark.parametrize(

    "value",

    [
        None,
        "invalid",
        "2026-11-27T10:00:00",
    ],
)
def test_invalid_timestamp(value):

    with pytest.raises(
        WorkflowIntegrityError
    ):

        parse_timestamp(value)


def test_timezone_normalization():

    assert parse_timestamp(

        "2026-11-27T15:30:00+05:30"

    ) == parse_timestamp(

        "2026-11-27T10:00:00+00:00"
    )


def test_count_mismatch_rejected():

    collection = make_collection()

    collection["summary"][
        "unique_exceptions"
    ] = 2

    with pytest.raises(
        WorkflowIntegrityError
    ):

        prepare_publication(collection)


def test_duplicate_identity_rejected():

    collection = make_collection()

    collection["exceptions"].append(

        collection["exceptions"][0]
    )

    with pytest.raises(
        WorkflowIntegrityError
    ):

        prepare_publication(collection)


def test_automatic_actions_rejected():

    collection = make_collection()

    collection["automatic_actions"] = True

    with pytest.raises(
        WorkflowIntegrityError
    ):

        prepare_publication(collection)


def test_production_release_rejected():

    collection = make_collection()

    collection["production_ready"] = True

    with pytest.raises(
        WorkflowIntegrityError
    ):

        prepare_publication(collection)
