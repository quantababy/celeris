
import json

from threading import Lock

import duckdb

from app.core.config import settings

from app.pipeline.anomalies.contracts import (
    safe_path,
    verify_fingerprint,
)

from app.pipeline.forecasting.artifacts import (
    read_forecast_manifest,
)

from app.pipeline.forecasting.runner import (
    ForecastRunner,
)


class ForecastService:

    def __init__(
        self,
        root=None,
    ):

        self.root = (
            root or settings.OUTPUT_DIR
        )

        self.lock = Lock()

    def latest(self):

        return read_forecast_manifest(
            self.root
        )

    def run(
        self,
        allow_provisional=False,
    ):

        if not self.lock.acquire(
            blocking=False
        ):

            raise RuntimeError(
                "Forecast execution already running"
            )

        try:

            return ForecastRunner(
                output_dir=self.root,
            ).run(
                allow_provisional=allow_provisional,
            )

        finally:

            self.lock.release()

    def artifact(
        self,
        name,
        run_id=None,
    ):

        manifest = self.latest()

        if (

            manifest is None

            or manifest.get("status")
            not in {
                "completed",
                "completed_provisional",
            }
        ):

            raise ValueError(
                "Forecast artifacts unavailable"
            )

        if (
            run_id is not None

            and run_id != manifest["run_id"]
        ):

            raise ValueError(
                "Forecast run changed; refresh report"
            )

        metadata = manifest[
            "artifacts"
        ].get(name)

        if metadata is None:

            raise FileNotFoundError(name)

        path = safe_path(
            self.root,

            metadata["path"],
        )

        verify_fingerprint(
            path,
            metadata,
        )

        return str(path)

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
        family=None,
        start=None,
        end=None,
    ):

        clauses = []

        params = []

        for column, value in [
            ("SKU_ID", sku),

            ("Region", region),

            ("Product_Family", family),
        ]:

            if value is not None:

                clauses.append(
                    f'"{column}" = ?'
                )

                params.append(value)

        if start is not None:

            clauses.append(
                '"Target_Date" >= ?'
            )

            params.append(start)

        if end is not None:

            clauses.append(
                '"Target_Date" <= ?'
            )

            params.append(end)

        condition = (

            " WHERE "
            + " AND ".join(clauses)

            if clauses

            else ""
        )

        return condition, params

    def forecasts(
        self,
        limit=50,
        offset=0,
        run_id=None,
        **filters,
    ):

        if (
            not 1 <= limit <= 200
            or offset < 0
        ):

            raise ValueError(
                "Invalid pagination"
            )

        path = self.artifact(

            "forecasts/forecast_p10_p50_p90.parquet",

            run_id,
        )

        condition, params = self.filters(
            **filters
        )

        with duckdb.connect(
            ":memory:"
        ) as db:

            total = db.execute(

                f"""
                SELECT COUNT(*)
                FROM read_parquet(?)
                {condition}
                """,

                [path, *params],
            ).fetchone()[0]

            rows = self.records(
                db.execute(

                    f"""
                    SELECT
                        Origin,
                        Target_Date,
                        SKU_ID,
                        Region,
                        Product_Family,
                        Horizon,
                        Point_Forecast,
                        P10,
                        P50,
                        P90,
                        Selected_Model,
                        Quantile_Method,
                        Selection_Level,
                        Calibration_Observations,
                        Uncertainty_Evidence_Status
                    FROM read_parquet(?)
                    {condition}
                    ORDER BY
                        Target_Date,
                        SKU_ID,
                        Region
                    LIMIT ? OFFSET ?
                    """,

                    [
                        path,
                        *params,
                        limit,
                        offset,
                    ],
                )
            )

        return {
            "total": total,

            "limit": limit,

            "offset": offset,

            "items": rows,
        }

    def series(
        self,
        sku=None,
        region=None,
        family=None,
        run_id=None,
    ):

        path = self.artifact(

            "forecasts/forecast_p10_p50_p90.parquet",

            run_id,
        )

        condition, params = self.filters(

            sku=sku,

            region=region,

            family=family,
        )

        with duckdb.connect(
            ":memory:"
        ) as db:

            return self.records(
                db.execute(

                    f"""
                    SELECT

                        Target_Date AS Date,

                        COUNT(*) AS Series_Count,

                        COUNT(Point_Forecast)
                            AS Available_Series,

                        CASE
                            WHEN COUNT(Point_Forecast)
                                = COUNT(*)
                            THEN SUM(Point_Forecast)
                            ELSE NULL
                        END AS Point_Forecast,

                        CASE
                            WHEN COUNT(*) = 1
                            THEN MAX(P10)
                            ELSE NULL
                        END AS P10,

                        CASE
                            WHEN COUNT(*) = 1
                            THEN MAX(P50)
                            ELSE NULL
                        END AS P50,

                        CASE
                            WHEN COUNT(*) = 1
                            THEN MAX(P90)
                            ELSE NULL
                        END AS P90

                    FROM read_parquet(?)

                    {condition}

                    GROUP BY Target_Date

                    ORDER BY Target_Date
                    """,

                    [path, *params],
                )
            )

    def hierarchy(
        self,
        level="portfolio",
        run_id=None,
    ):

        allowed = {
            "portfolio",
            "family",
            "region",
            "family_region",
            "sku",
            "sku_region",
        }

        if level not in allowed:

            raise ValueError(
                "Invalid hierarchy level"
            )

        path = self.artifact(

            "forecasts/forecast_hierarchy.parquet",

            run_id,
        )

        with duckdb.connect(
            ":memory:"
        ) as db:

            return self.records(
                db.execute(

                    """
                    SELECT *
                    FROM read_parquet(?)
                    WHERE Level = ?
                    ORDER BY Target_Date, Node_ID
                    LIMIT 10000
                    """,

                    [path, level],
                )
            )

    def metrics(
        self,
        level="holdout",
        run_id=None,
    ):

        allowed = {
            "portfolio",
            "holdout",
            "by_origin",
            "by_horizon",
            "by_demand_class",
            "by_family",
            "by_region",
        }

        if level not in allowed:

            raise ValueError(
                "Invalid metric level"
            )

        path = self.artifact(

            "forecasts/backtest_metrics.parquet",

            run_id,
        )

        with duckdb.connect(
            ":memory:"
        ) as db:

            return self.records(
                db.execute(

                    """
                    SELECT *
                    FROM read_parquet(?)
                    WHERE Report_Level = ?
                    ORDER BY wape NULLS LAST
                    LIMIT 10000
                    """,

                    [path, level],
                )
            )

    def dimensions(
        self,
        run_id=None,
    ):

        path = self.artifact(

            "forecasts/forecast_p10_p50_p90.parquet",

            run_id,
        )

        result = {}

        with duckdb.connect(
            ":memory:"
        ) as db:

            for column in [
                "SKU_ID",
                "Region",
                "Product_Family",
            ]:

                result[column] = [

                    value[0]

                    for value in db.execute(

                        f"""
                        SELECT DISTINCT "{column}"
                        FROM read_parquet(?)
                        WHERE "{column}" IS NOT NULL
                        ORDER BY "{column}"
                        """,

                        [path],
                    ).fetchall()
                ]

        return result


forecast_service = ForecastService()
