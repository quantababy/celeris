
import hashlib
import json

from app.pipeline.exceptions.contracts import (
    ExceptionSignal,
)


def stable_hash(payload):

    serialized = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )

    return hashlib.sha256(
        serialized.encode("utf-8")
    ).hexdigest()


def exception_identity(
    signal: ExceptionSignal,
):

    return stable_hash({

        "identity_version": 1,

        "source": signal.source.value,

        "signal": signal.signal,

        "scope": signal.scope.model_dump(
            mode="json"
        ),
    })


def group_identity(
    signal: ExceptionSignal,
):

    scope = signal.scope

    if (
        scope.sku is not None
        and scope.region is not None
    ):

        return stable_hash({

            "group_version": 1,

            "kind": "sku_region",

            "sku": scope.sku,

            "region": scope.region,
        })

    # Avoid grouping unrelated portfolio-level
    # incidents under one all-null identifier.

    return stable_hash({

        "group_version": 1,

        "kind": "exception",

        "exception_id":
            exception_identity(signal),
    })


def evidence_identity(evidence):

    return stable_hash(

        evidence.model_dump(
            mode="json"
        )
    )
