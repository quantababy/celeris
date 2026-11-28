
from copy import deepcopy
from datetime import datetime, timezone

from app.pipeline.exceptions.contracts import (
    NormalizedException,
)

from app.pipeline.exceptions.identity import (
    stable_hash,
)

from app.pipeline.exceptions.workflow_contracts import (
    WorkflowIntegrityError,
)


VOLATILE_FIELDS = {
    "started_at",
    "finished_at",
    "duration_seconds",
    "publication",
}


def parse_timestamp(value):

    try:

        result = datetime.fromisoformat(
            value
        )

        if result.tzinfo is None:

            raise ValueError(
                "Timezone required"
            )

        return result.astimezone(
            timezone.utc
        )

    except (
        ValueError,
        TypeError,
        AttributeError,
    ) as error:

        raise WorkflowIntegrityError(
            "Invalid collection timestamp"
        ) from error


def validate_identity(item):

    expected = stable_hash({

        "identity_version": 1,

        "source": item.source.value,

        "signal": item.signal,

        "scope": item.scope.model_dump(
            mode="json"
        ),
    })

    if item.exception_id != expected:

        raise WorkflowIntegrityError(
            "Exception identity mismatch"
        )

    scope = item.scope

    if (
        scope.sku is not None
        and scope.region is not None
    ):

        group = stable_hash({

            "group_version": 1,

            "kind": "sku_region",

            "sku": scope.sku,

            "region": scope.region,
        })

    else:

        group = stable_hash({

            "group_version": 1,

            "kind": "exception",

            "exception_id": expected,
        })

    if item.group_id != group:

        raise WorkflowIntegrityError(
            "Exception group identity mismatch"
        )

    if not item.evidence:

        raise WorkflowIntegrityError(
            "Exception evidence unavailable"
        )

    if any(

        evidence.source != item.source

        for evidence in item.evidence
    ):

        raise WorkflowIntegrityError(
            "Exception evidence source mismatch"
        )

    return True


def content_fingerprint(collection):

    payload = {

        key: value

        for key, value in collection.items()

        if key not in VOLATILE_FIELDS
    }

    payload = deepcopy(payload)

    payload["exceptions"] = sorted(

        payload["exceptions"],

        key=lambda item:
            item["exception_id"],
    )

    return stable_hash(payload)


def prepare_publication(collection):

    if not isinstance(collection, dict):

        raise WorkflowIntegrityError(
            "Invalid collector output"
        )

    if collection.get(
        "production_ready"
    ) is not False:

        raise WorkflowIntegrityError(
            "Production publication disabled"
        )

    if collection.get(
        "automatic_actions"
    ) is not False:

        raise WorkflowIntegrityError(
            "Automatic publication actions disabled"
        )

    required = {

        "exceptions",

        "groups",

        "summary",

        "source_coverage",

        "coverage_gaps",

        "source_inventory",

        "configuration_inventory",

        "configuration_fingerprint",

        "source_snapshot",

        "started_at",

        "finished_at",
    }

    missing = required - collection.keys()

    if missing:

        raise WorkflowIntegrityError(

            "Incomplete collector provenance: "

            + ", ".join(sorted(missing))
        )

    started = parse_timestamp(
        collection["started_at"]
    )

    finished = parse_timestamp(
        collection["finished_at"]
    )

    if finished < started:

        raise WorkflowIntegrityError(
            "Invalid collection chronology"
        )

    if not isinstance(
        collection["exceptions"],
        list,
    ):

        raise WorkflowIntegrityError(
            "Invalid exception collection"
        )

    inventory = {

        (

            row["source"],

            row["run_id"],

            row["artifact"],

            row["sha256"],
        )

        for row in collection["source_inventory"]

        if row.get(
            "integrity_verified_at_read"
        ) is True
    }

    available = {

        row["source"]

        for row in collection["source_coverage"]

        if row["status"] == "collected"
    }

    if not available:

        raise WorkflowIntegrityError(
            "No collected analytical sources"
        )

    identifiers = set()

    for raw in collection["exceptions"]:

        item = NormalizedException.model_validate(
            raw
        )

        validate_identity(item)

        if item.exception_id in identifiers:

            raise WorkflowIntegrityError(
                "Duplicate exception identity"
            )

        identifiers.add(
            item.exception_id
        )

        if item.source.value not in available:

            raise WorkflowIntegrityError(
                "Exception source not collected"
            )

        for evidence in item.evidence:

            key = (

                evidence.source.value,

                evidence.run_id,

                evidence.artifact,

                evidence.artifact_sha256,
            )

            if key not in inventory:

                raise WorkflowIntegrityError(
                    "Unregistered publication evidence"
                )

    if collection["summary"].get(
        "unique_exceptions"
    ) != len(identifiers):

        raise WorkflowIntegrityError(
            "Publication exception count mismatch"
        )

    output = deepcopy(collection)

    output["publication"] = {

        "schema_version": 1,

        "content_sha256":
            content_fingerprint(collection),

        "collection_started_at":
            started.isoformat(),

        "collection_finished_at":
            finished.isoformat(),

        "production_ready": False,

        "automatic_actions": False,
    }

    return output
