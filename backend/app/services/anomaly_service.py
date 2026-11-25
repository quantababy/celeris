import json
from threading import Lock

import duckdb

from app.core.config import settings

from app.pipeline.anomalies.runner import (
    AnomalyRunner,
)

from app.pipeline.anomalies.artifacts import (
    read_anomaly_manifest,
)

from app.pipeline.anomalies.contracts import (
    safe_path,
    verify_fingerprint,
)


class AnomalyBusyError(RuntimeError):
    pass


class AnomalyUnavailableError(RuntimeError):
    pass


class AnomalyService:

    def __init__(self):

        self.root = settings.OUTPUT_DIR

        self.lock = Lock()

    def run(self):

        if not self.lock.acquire(
            blocking=False
        ):

            raise AnomalyBusyError(
                "Anomaly pipeline already running"
            )

        try:

            return AnomalyRunner().run()

        finally:

            self.lock.release()

    def latest(self):

        return read_anomaly_manifest(
            self.root
        )

    def artifact(
        self,
        name: str,
        run_id: str | None = None,
    ):

        manifest = self.latest()

        if (
            manifest is None
            or manifest["status"] not in {
                "completed",
                "completed_provisional",
            }
        ):

            raise AnomalyUnavailableError(
                "No usable anomaly analysis exists"
            )

        if (
            run_id is not None
            and manifest["run_id"] != run_id
        ):

            raise AnomalyUnavailableError(
                "Analysis changed; refresh the dashboard"
            )

        metadata = manifest.get(
            "artifacts", {}
        ).get(name)

        if metadata is None:

            raise AnomalyUnavailableError(
                f"Artifact unavailable: {name}"
            )

        path = safe_path(
            self.root,
            metadata["path"],
        )

        verify_fingerprint(
            path,
            metadata,
        )

        return path

    @staticmethod
    def records(relation):

        return json.loads(
            relation.df().to_json(
                orient="records",
                date_format="iso",
            )
        )

    @staticmethod
    def filters(
        sku=None,
        region=None,
        anomaly=None,
        start=None,
        end=None,
    ):

        conditions = []
        params = []

        for column, value in (
            ("SKU_ID", sku),
            ("Region", region),
            ("final_anomaly", anomaly),
        ):

            if value:

                conditions.append(
                    f'"{column}" = ?'
                )

                params.append(value)

        if start:

            conditions.append(
                '"Date" >= CAST(? AS DATE)'
            )

            params.append(start)

        if end:

            conditions.append(
                '"Date" <= CAST(? AS DATE)'
            )

            params.append(end)

        where = (
            " WHERE " + " AND ".join(conditions)
            if conditions
            else ""
        )

        return where, params

    def register(
        self,
        limit=50,
        offset=0,
        sku=None,
        region=None,
        anomaly=None,
        start=None,
        end=None,
        run_id=None,
    ):

        path = self.artifact(
            "reports/anomaly_register.parquet",
            run_id,
        )

        where, params = self.filters(
            sku=sku,
            region=region,
            anomaly=anomaly,
            start=start,
            end=end,
        )

        with duckdb.connect(":memory:") as connection:

            total = connection.execute(
                f"""
                SELECT COUNT(*)
                FROM read_parquet(?)
                {where}
                """,
                [str(path), *params],
            ).fetchone()[0]

            query = connection.execute(
                f"""
                SELECT
                    Date,
                    SKU_ID,
                    Region,
                    Units_Observed,
                    Demand_Unconstrained,
                    Demand_Adjustment,
                    final_anomaly,
                    final_category,
                    anomaly_score,
                    severity,
                    final_resolution,
                    resolution_reason,
                    final_evidence_codes,
                    event_ids,
                    demand_method
                FROM read_parquet(?)
                {where}
                ORDER BY
                    Date DESC,
                    SKU_ID,
                    Region
                LIMIT ? OFFSET ?
                """,
                [
                    str(path),
                    *params,
                    limit,
                    offset,
                ],
            )

            rows = self.records(query)

        return {
            "total": total,
            "limit": limit,
            "offset": offset,
            "rows": rows,
        }

    def quality(
        self,
        limit=50,
        offset=0,
        run_id=None,
    ):

        path = self.artifact(
            "reports/quality_anomalies.parquet",
            run_id,
        )

        with duckdb.connect(":memory:") as connection:

            total = connection.execute(
                """
                SELECT COUNT(*)
                FROM read_parquet(?)
                """,
                [str(path)],
            ).fetchone()[0]

            rows = self.records(
                connection.execute(
                    """
                    SELECT *
                    FROM read_parquet(?)
                    ORDER BY
                        filename,
                        row_reference,
                        issue_id
                    LIMIT ? OFFSET ?
                    """,
                    [str(path), limit, offset],
                )
            )

        return {
            "total": total,
            "rows": rows,
            "limit": limit,
            "offset": offset,
        }

    def demand_series(
        self,
        sku=None,
        region=None,
        start=None,
        end=None,
        run_id=None,
    ):

        path = self.artifact(
            "clean/demand_unconstrained.parquet",
            run_id,
        )

        where, params = self.filters(
            sku=sku,
            region=region,
            start=start,
            end=end,
        )

        with duckdb.connect(":memory:") as connection:

            query = connection.execute(
                f"""
                SELECT
                    Date,

                    SUM(
                        CASE
                            WHEN Units_Observed IS NOT NULL
                            AND Demand_Unconstrained IS NOT NULL
                            THEN Units_Observed
                        END
                    ) AS observed,

                    SUM(
                        CASE
                            WHEN Units_Observed IS NOT NULL
                            AND Demand_Unconstrained IS NOT NULL
                            THEN Demand_Unconstrained
                        END
                    ) AS unconstrained,

                    COUNT(*) AS grid_rows,

                    COUNT(*) FILTER (
                        WHERE row_status <> 'structural'
                        AND Demand_Unconstrained IS NULL
                    ) AS unknown_rows,

                    COUNT(*) FILTER (
                        WHERE Units_Observed IS NOT NULL
                        AND Demand_Unconstrained IS NOT NULL
                    ) AS comparable_rows

                FROM read_parquet(?)
                {where}
                GROUP BY Date
                ORDER BY Date
                """,
                [str(path), *params],
            )

            return self.records(query)

    def dimensions(self, run_id=None):

        path = self.artifact(
            "clean/demand_unconstrained.parquet",
            run_id,
        )

        result = {}

        with duckdb.connect(":memory:") as connection:

            for column in (
                "SKU_ID",
                "Region",
            ):

                rows = connection.execute(
                    f"""
                    SELECT DISTINCT "{column}"
                    FROM read_parquet(?)
                    WHERE "{column}" IS NOT NULL
                    ORDER BY "{column}"
                    """,
                    [str(path)],
                ).fetchall()

                result[column] = [
                    str(row[0])
                    for row in rows
                ]

        return result


anomaly_service = AnomalyService()