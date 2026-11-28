import json
import re

from datetime import datetime, timezone
from uuid import UUID

from app.pipeline.exceptions.contracts import (
    NormalizedException,
)

from app.pipeline.exceptions.identity import (
    stable_hash,
)

from app.pipeline.exceptions.workflow_contracts import (
    WorkflowConflict,
    WorkflowNotFound,
    WorkflowIntegrityError,
)

from app.pipeline.exceptions.publication import (
    prepare_publication,
    parse_timestamp,
)

def now():

    return datetime.now(
        timezone.utc
    ).isoformat()


def canonical_json(payload):

    return json.dumps(

        payload,

        sort_keys=True,

        separators=(",", ":"),

        ensure_ascii=False,

        allow_nan=False,
    )


class ExceptionWorkflowRepository:

    def __init__(self, database):

        self.database = database

    
    @staticmethod
    def publication_gate(
        connection,
        metadata,
    ):

        publication = metadata.get(
            "publication"
        )

        if publication is None:
            return None

        rows = connection.execute(

            """
            SELECT run_id, metadata_json
            FROM exception_runs
            ORDER BY rowid DESC
            """

        )

        for row in rows:

            previous_metadata = json.loads(
                row["metadata_json"]
            )

            previous = previous_metadata.get(
                "publication"
            )

            if previous is None:
                continue

            if (

                previous["content_sha256"]

                == publication["content_sha256"]
            ):

                return {

                    "run_id": row["run_id"],

                    "idempotent": True,

                    "created_cases": 0,

                    "observed_cases": 0,

                    "recurrences_detected": 0,
                }

            if parse_timestamp(

                publication["collection_started_at"]

            ) <= parse_timestamp(

                previous["collection_started_at"]
            ):

                raise WorkflowConflict(
                    "Older or ambiguous analytical "
                    "collection cannot replace "
                    "a newer publication"
                )

            # Only the latest orchestrated
            # publication determines chronology.

            break

        return None


    @staticmethod
    def get_case(connection, exception_id):

        row = connection.execute(

            """
            SELECT *
            FROM exception_cases
            WHERE exception_id = ?
            """,

            (exception_id,),

        ).fetchone()

        if row is None:

            raise WorkflowNotFound(
                "Exception case not found"
            )

        return dict(row)

    @staticmethod
    def check_version(case, expected_version):

        if case["version"] != expected_version:

            raise WorkflowConflict(

                f"Stale case version: "

                f"expected {expected_version}, "

                f"current {case['version']}"
            )

    @staticmethod
    def add_event(
        connection,
        exception_id,
        event_type,
        actor,
        version,
        timestamp,
        previous_status=None,
        new_status=None,
        run_id=None,
        details=None,
    ):

        connection.execute(

            """
            INSERT INTO exception_events (

                exception_id,
                event_type,
                actor,
                previous_status,
                new_status,
                case_version,
                run_id,
                details_json,
                created_at

            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,

            (

                exception_id,

                event_type,

                actor,

                previous_status,

                new_status,

                version,

                run_id,

                canonical_json(
                    details or {}
                ),

                timestamp,
            ),
        )

    @staticmethod
    def add_note(
        connection,
        exception_id,
        actor,
        text,
        version,
        timestamp,
    ):

        connection.execute(

            """
            INSERT INTO exception_notes (

                exception_id,
                actor,
                text,
                case_version,
                created_at

            ) VALUES (?, ?, ?, ?, ?)
            """,

            (

                exception_id,

                actor,

                text,

                version,

                timestamp,
            ),
        )

    @staticmethod
    def prepare_collection(collection):

        if not isinstance(collection, dict):

            raise WorkflowIntegrityError(
                "Invalid analytical collection"
            )

        if collection.get(
            "production_ready"
        ) is not False:

            raise WorkflowIntegrityError(
                "Unsupported production release state"
            )

        if collection.get(
            "automatic_actions"
        ) is not False:

            raise WorkflowIntegrityError(
                "Unsupported automatic action state"
            )

        raw = collection.get(
            "exceptions"
        )

        if not isinstance(raw, list):

            raise WorkflowIntegrityError(
                "Missing normalized exceptions"
            )

        if len(raw) > 500000:

            raise WorkflowIntegrityError(
                "Collection size limit exceeded"
            )

        items = [

            NormalizedException.model_validate(
                item
            ).model_dump(mode="json")

            for item in raw
        ]

        identifiers = [

            item["exception_id"]

            for item in items
        ]

        if len(identifiers) != len(
            set(identifiers)
        ):

            raise WorkflowIntegrityError(
                "Duplicate normalized exception IDs"
            )

        for item in items:

            if item["status"] != "open":

                raise WorkflowIntegrityError(
                    "Analytical collection contains "
                    "planner workflow state"
                )

            if not item["evidence"]:

                raise WorkflowIntegrityError(
                    "Exception evidence unavailable"
                )

        summary = collection.get(
            "summary", {}
        )

        if summary.get(
            "unique_exceptions"
        ) != len(items):

            raise WorkflowIntegrityError(
                "Collection count mismatch"
            )

        items.sort(

            key=lambda item:
                item["exception_id"]
        )

        metadata = {

            key: value

            for key, value in collection.items()

            if key != "exceptions"
        }

        digest = stable_hash({

            "metadata": metadata,

            "exceptions": items,
        })

        return items, metadata, digest

    def ingest(self, run_id, collection):

        try:

            run_id = UUID(
                str(run_id)
            ).hex

        except (
            ValueError,
            TypeError,
            AttributeError,
        ) as error:

            raise WorkflowIntegrityError(
                "Invalid exception run identifier"
            ) from error

        if (
            isinstance(collection, dict)
            and "publication" in collection
        ):

            collection = prepare_publication(
                collection
            )

        items, metadata, digest = (
            self.prepare_collection(
                collection
            )
        )

        timestamp = now()

        created = 0

        observed = 0

        recurring = 0

        with self.database.transaction(
            write=True
        ) as connection:

            existing = connection.execute(

                """
                SELECT payload_sha256
                FROM exception_runs
                WHERE run_id = ?
                """,

                (run_id,),

            ).fetchone()

            if existing is not None:

                if (
                    existing["payload_sha256"]
                    != digest
                ):

                    raise WorkflowIntegrityError(
                        "Run identifier already used "
                        "with different evidence"
                    )

                return {

                    "run_id": run_id,

                    "idempotent": True,

                    "created_cases": 0,

                    "observed_cases": 0,

                    "recurrences_detected": 0,
                }

            # Enforce publication identity and chronology inside the write
            # transaction, before inserting a new run or mutating cases.
            publication_result = self.publication_gate(
                connection,
                metadata,
            )

            if publication_result is not None:
                return publication_result

            connection.execute(

                """
                INSERT INTO exception_runs (

                    run_id,

                    payload_sha256,

                    metadata_json,

                    created_at

                ) VALUES (?, ?, ?, ?)
                """,

                (

                    run_id,

                    digest,

                    canonical_json(metadata),

                    timestamp,
                ),
            )

            for item in items:

                identifier = item[
                    "exception_id"
                ]

                scope = item["scope"]

                existing_case = connection.execute(

                    """
                    SELECT *
                    FROM exception_cases
                    WHERE exception_id = ?
                    """,

                    (identifier,),

                ).fetchone()

                if existing_case is None:

                    version = 1

                    connection.execute(

                        """
                        INSERT INTO exception_cases (

                            exception_id,
                            group_id,
                            source,
                            signal,
                            sku,
                            region,
                            priority,
                            status,
                            owner,
                            version,
                            first_seen_at,
                            last_seen_at,
                            first_run_id,
                            latest_run_id,
                            observation_count,
                            recurrence_pending,
                            updated_at

                        ) VALUES (
                            ?, ?, ?, ?, ?, ?, ?,
                            ?, ?, ?, ?, ?, ?, ?,
                            ?, ?, ?
                        )
                        """,

                        (

                            identifier,

                            item["group_id"],

                            item["source"],

                            item["signal"],

                            scope["sku"],

                            scope["region"],

                            item["priority"],

                            "open",

                            None,

                            version,

                            timestamp,

                            timestamp,

                            run_id,

                            run_id,

                            1,

                            0,

                            timestamp,
                        ),
                    )

                    self.add_event(

                        connection,

                        identifier,

                        "created",

                        "system:collector",

                        version,

                        timestamp,

                        new_status="open",

                        run_id=run_id,
                    )

                    created += 1

                else:

                    case = dict(
                        existing_case
                    )

                    for key, value in {

                        "group_id":
                            item["group_id"],

                        "source":
                            item["source"],

                        "signal":
                            item["signal"],

                        "sku":
                            scope["sku"],

                        "region":
                            scope["region"],

                    }.items():

                        if case[key] != value:

                            raise WorkflowIntegrityError(
                                "Exception identity conflict"
                            )

                    version = (
                        case["version"] + 1
                    )

                    recurrence = False

                    if (
                        case["status"] == "resolved"
                        and not case["recurrence_pending"]
                    ):
                        previous = connection.execute(
                            """
                            SELECT evidence_sha256, payload_json
                            FROM exception_observations
                            WHERE exception_id = ? AND run_id = ?
                            """,
                            (identifier, case["latest_run_id"]),
                        ).fetchone()

                        if previous is None:
                            raise WorkflowIntegrityError(
                                "Latest observation unavailable"
                            )

                        try:
                            previous_payload = json.loads(
                                previous["payload_json"]
                            )
                            previous_digest = stable_hash(previous_payload)
                        except (ValueError, TypeError) as error:
                            raise WorkflowIntegrityError(
                                "Invalid previous observation payload"
                            ) from error

                        if previous_digest != previous["evidence_sha256"]:
                            raise WorkflowIntegrityError(
                                "Observation fingerprint mismatch"
                            )

                        # Compare this case's normalized evidence, not the
                        # collection fingerprint or an unrelated source run.
                        recurrence = stable_hash(item) != previous_digest

                    connection.execute(

                        """
                        UPDATE exception_cases
                        SET

                            priority = ?,

                            latest_run_id = ?,

                            last_seen_at = ?,

                            observation_count =
                                observation_count + 1,

                            recurrence_pending = ?,

                            version = ?,

                            updated_at = ?

                        WHERE exception_id = ?
                        """,

                        (

                            item["priority"],

                            run_id,

                            timestamp,

                            int(

                                recurrence

                                or case[
                                    "recurrence_pending"
                                ]
                            ),

                            version,

                            timestamp,

                            identifier,
                        ),
                    )

                    self.add_event(

                        connection,

                        identifier,

                        "observed",

                        "system:collector",

                        version,

                        timestamp,

                        run_id=run_id,
                    )

                    observed += 1

                    if recurrence:

                        self.add_event(

                            connection,

                            identifier,

                            "recurrence_detected",

                            "system:collector",

                            version,

                            timestamp,

                            previous_status="resolved",

                            new_status="resolved",

                            run_id=run_id,

                            details={

                                "automatic_reopen":
                                    False,
                            },
                        )

                        recurring += 1

                connection.execute(

                    """
                    INSERT INTO exception_observations (

                        run_id,

                        exception_id,

                        evidence_sha256,

                        payload_json,

                        observed_at

                    ) VALUES (?, ?, ?, ?, ?)
                    """,

                    (

                        run_id,

                        identifier,

                        stable_hash(item),

                        canonical_json(item),

                        timestamp,
                    ),
                )

        return {

            "run_id": run_id,

            "idempotent": False,

            "created_cases": created,

            "observed_cases": observed,

            "recurrences_detected": recurring,
        }

    def get(self, exception_id):

        with self.database.transaction() as connection:

            return self.get_case(

                connection,

                exception_id,
            )

    def list_cases(
        self,
        status=None,
        source=None,
        priority=None,
        sku=None,
        region=None,
        limit=50,
        offset=0,
    ):

        if not 1 <= limit <= 500:

            raise ValueError(
                "Invalid page size"
            )

        if offset < 0:

            raise ValueError(
                "Invalid page offset"
            )

        conditions = []

        values = []

        filters = {

            "status": status,

            "source": source,

            "priority": priority,

            "sku": sku,

            "region": region,
        }

        for key, value in filters.items():

            if value is not None:

                conditions.append(
                    f"{key} = ?"
                )

                values.append(value)

        where = (

            " WHERE "
            + " AND ".join(conditions)

            if conditions

            else ""
        )

        with self.database.transaction() as connection:

            total = connection.execute(

                "SELECT COUNT(*) "
                "FROM exception_cases"
                + where,

                values,

            ).fetchone()[0]

            rows = connection.execute(

                """
                SELECT *
                FROM exception_cases
                """

                + where

                + " ORDER BY "
                + (
                    "exception_id"
                    if priority is not None
                    else "CASE priority WHEN 'critical' THEN 0 "
                         "WHEN 'high' THEN 1 WHEN 'medium' THEN 2 "
                         "ELSE 3 END, exception_id"
                )
                + " LIMIT ? OFFSET ?",

                [

                    *values,

                    limit,

                    offset,
                ],

            ).fetchall()

            return {

                "total": total,

                "limit": limit,

                "offset": offset,

                "items": [

                    dict(row)

                    for row in rows
                ],
            }

    def detail(self, exception_id):

        with self.database.transaction() as connection:

            case = self.get_case(

                connection,

                exception_id,
            )

            observation = connection.execute(

                """
                SELECT *
                FROM exception_observations
                WHERE exception_id = ?
                    AND run_id = ?
                """,

                (

                    exception_id,

                    case["latest_run_id"],
                ),

            ).fetchone()

            if observation is None:

                raise WorkflowIntegrityError(
                    "Latest observation unavailable"
                )

            payload = json.loads(
                observation["payload_json"]
            )

            if stable_hash(payload) != (
                observation["evidence_sha256"]
            ):

                raise WorkflowIntegrityError(
                    "Observation fingerprint mismatch"
                )

            return {

                "case": case,

                "observation": payload,
            }

    def history(
        self,
        exception_id,
        limit=100,
        offset=0,
    ):

        if not 1 <= limit <= 500:

            raise ValueError(
                "Invalid history page size"
            )

        if offset < 0:

            raise ValueError(
                "Invalid history offset"
            )

        with self.database.transaction() as connection:

            self.get_case(
                connection,
                exception_id,
            )

            total = connection.execute(

                """
                SELECT COUNT(*)
                FROM exception_events
                WHERE exception_id = ?
                """,

                (exception_id,),

            ).fetchone()[0]

            rows = connection.execute(

                """
                SELECT *
                FROM exception_events
                WHERE exception_id = ?
                ORDER BY event_id DESC
                LIMIT ? OFFSET ?
                """,

                (

                    exception_id,

                    limit,

                    offset,
                ),

            ).fetchall()

            events = []

            for row in rows:

                item = dict(row)

                item["details"] = json.loads(

                    item.pop("details_json")
                )

                events.append(item)

            return {

                "total": total,

                "limit": limit,

                "offset": offset,

                "items": events,
            }
