
import json

from app.pipeline.exceptions.identity import (
    stable_hash,
)

from app.pipeline.exceptions.workflow_contracts import (
    WorkflowNotFound,
    WorkflowIntegrityError,
)


class ExceptionWorkflowQueries:

    def __init__(self, database):

        self.database = database

    @staticmethod
    def latest_publication(connection):

        rows = connection.execute(

            """
            SELECT *
            FROM exception_runs
            ORDER BY rowid DESC
            """
        )

        for row in rows:

            metadata = json.loads(
                row["metadata_json"]
            )

            if "publication" in metadata:

                return {

                    "run_id": row["run_id"],

                    "created_at": row["created_at"],

                    "payload_sha256":
                        row["payload_sha256"],

                    "metadata": metadata,
                }

        return None

    def latest(self):

        with self.database.transaction() as connection:

            return self.latest_publication(
                connection
            )

    def summary(self):

        with self.database.transaction() as connection:

            latest = self.latest_publication(
                connection
            )

            latest_id = (

                latest["run_id"]

                if latest is not None

                else None
            )

            status_counts = {

                "open": 0,

                "acknowledged": 0,

                "investigating": 0,

                "resolved": 0,
            }

            for row in connection.execute(

                """
                SELECT status, COUNT(*) AS count
                FROM exception_cases
                GROUP BY status
                """
            ):

                status_counts[row["status"]] = (
                    row["count"]
                )

            counts = connection.execute(

                """
                SELECT

                    COUNT(*) AS total_cases,

                    COALESCE(SUM(
                        CASE WHEN status != 'resolved'
                        THEN 1 ELSE 0 END
                    ), 0) AS active_cases,

                    COALESCE(SUM(
                        recurrence_pending
                    ), 0) AS recurrence_pending,

                    COALESCE(SUM(
                        CASE WHEN latest_run_id = ?
                        THEN 1 ELSE 0 END
                    ), 0) AS latest_publication_cases,

                    COALESCE(SUM(
                        CASE WHEN priority = 'critical'
                            AND status != 'resolved'
                        THEN 1 ELSE 0 END
                    ), 0) AS active_critical,

                    COALESCE(SUM(
                        CASE WHEN priority = 'high'
                            AND status != 'resolved'
                        THEN 1 ELSE 0 END
                    ), 0) AS active_high

                FROM exception_cases
                """,

                (latest_id,),

            ).fetchone()

            source_counts = {

                row["source"]: row["count"]

                for row in connection.execute(

                    """
                    SELECT source, COUNT(*) AS count
                    FROM exception_cases
                    GROUP BY source
                    """
                )
            }

            metadata = (

                latest["metadata"]

                if latest is not None

                else {}
            )

            return {

                **dict(counts),

                "status_counts":
                    status_counts,

                "source_counts":
                    source_counts,

                "latest_publication_id":
                    latest_id,

                "publication_available":
                    latest is not None,

                "historical_only_cases": (

                    counts["total_cases"]

                    - counts["latest_publication_cases"]
                ),

                "source_coverage":
                    metadata.get("source_coverage"),

                "coverage_gaps":
                    metadata.get("coverage_gaps"),

                "upstream_currentness_verified": False,

                "production_ready": False,

                "automatic_actions": False,
            }

    def runs(
        self,
        limit=50,
        offset=0,
    ):

        if not 1 <= limit <= 500:

            raise ValueError(
                "Invalid run page size"
            )

        if offset < 0:

            raise ValueError(
                "Invalid run page offset"
            )

        with self.database.transaction() as connection:

            total = connection.execute(

                """
                SELECT COUNT(*)
                FROM exception_runs
                """

            ).fetchone()[0]

            rows = connection.execute(

                """
                SELECT *
                FROM exception_runs
                ORDER BY rowid DESC
                LIMIT ? OFFSET ?
                """,

                (limit, offset),

            ).fetchall()

            items = []

            for row in rows:

                metadata = json.loads(
                    row["metadata_json"]
                )

                items.append({

                    "run_id": row["run_id"],

                    "created_at": row["created_at"],

                    "payload_sha256":
                        row["payload_sha256"],

                    "summary":
                        metadata.get("summary"),

                    "publication":
                        metadata.get("publication"),

                    "source_coverage":
                        metadata.get("source_coverage"),

                    "procurement_demand_lineage":
                        metadata.get("procurement_demand_lineage"),
                })

            return {

                "total": total,

                "limit": limit,

                "offset": offset,

                "items": items,
            }

    def verify_run(self, run_id):

        with self.database.transaction() as connection:

            run = connection.execute(

                """
                SELECT *
                FROM exception_runs
                WHERE run_id = ?
                """,

                (run_id,),

            ).fetchone()

            if run is None:

                raise WorkflowNotFound(
                    "Exception run not found"
                )

            metadata = json.loads(
                run["metadata_json"]
            )

            rows = connection.execute(

                """
                SELECT *
                FROM exception_observations
                WHERE run_id = ?
                ORDER BY exception_id
                """,

                (run_id,),

            )

            items = []

            for row in rows:

                payload = json.loads(
                    row["payload_json"]
                )

                if stable_hash(payload) != (
                    row["evidence_sha256"]
                ):

                    raise WorkflowIntegrityError(
                        "Observation fingerprint mismatch"
                    )

                if payload["exception_id"] != (
                    row["exception_id"]
                ):

                    raise WorkflowIntegrityError(
                        "Observation identity mismatch"
                    )

                items.append(payload)

            digest = stable_hash({

                "metadata": metadata,

                "exceptions": items,
            })

            if digest != run["payload_sha256"]:

                raise WorkflowIntegrityError(
                    "Stored collection fingerprint mismatch"
                )

            return {

                "run_id": run_id,

                "observations_verified": len(items),

                "payload_sha256": digest,

                "integrity_verified": True,

                "upstream_currentness_verified": False,

                "production_ready": False,
            }

    def observations(
        self,
        exception_id,
        limit=50,
        offset=0,
    ):

        if not 1 <= limit <= 500:

            raise ValueError(
                "Invalid observation page size"
            )

        if offset < 0:

            raise ValueError(
                "Invalid observation offset"
            )

        with self.database.transaction() as connection:

            exists = connection.execute(

                """
                SELECT 1 FROM exception_cases
                WHERE exception_id = ?
                """,

                (exception_id,),

            ).fetchone()

            if exists is None:

                raise WorkflowNotFound(
                    "Exception case not found"
                )

            total = connection.execute(

                """
                SELECT COUNT(*)
                FROM exception_observations
                WHERE exception_id = ?
                """,

                (exception_id,),

            ).fetchone()[0]

            rows = connection.execute(

                """
                SELECT observation.*
                FROM exception_observations observation

                JOIN exception_runs run
                    ON observation.run_id = run.run_id

                WHERE observation.exception_id = ?

                ORDER BY run.rowid DESC

                LIMIT ? OFFSET ?
                """,

                (
                    exception_id,
                    limit,
                    offset,
                ),

            ).fetchall()

            items = []

            for row in rows:

                payload = json.loads(
                    row["payload_json"]
                )

                if stable_hash(payload) != (
                    row["evidence_sha256"]
                ):

                    raise WorkflowIntegrityError(
                        "Observation fingerprint mismatch"
                    )

                if payload["exception_id"] != exception_id:

                    raise WorkflowIntegrityError(
                        "Observation identity mismatch"
                    )

                items.append({

                    "run_id": row["run_id"],

                    "observed_at":
                        row["observed_at"],

                    "evidence_sha256":
                        row["evidence_sha256"],

                    "observation": payload,
                })

            return {

                "total": total,

                "limit": limit,

                "offset": offset,

                "items": items,
            }
