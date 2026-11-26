
import json

from pathlib import Path
from datetime import date

import duckdb

from app.core.config import settings

from app.pipeline.cleaning.artifacts import (
    read_latest_manifest,
)

from app.pipeline.anomalies.artifacts import (
    read_anomaly_manifest,
)

from app.pipeline.features.artifacts import (
    read_feature_manifest,
)

from app.pipeline.forecasting.artifacts import (
    read_forecast_manifest,
    read_backtest_manifest,
)

from app.pipeline.anomalies.contracts import (
    safe_path,
    verify_fingerprint,
)


USABLE = {
    "completed",
    "completed_provisional",
}


class AnalyticsUnavailable(ValueError):
    pass


class AnalyticsService:

    def __init__(self, root=None):

        self.root = Path(
            root or settings.OUTPUT_DIR
        )

    def manifests(self):

        return {
            "cleaning": read_latest_manifest(
                self.root
            ),

            "anomalies": read_anomaly_manifest(
                self.root
            ),

            "features": read_feature_manifest(
                self.root
            ),

            "backtesting": read_backtest_manifest(
                self.root
            ),

            "forecasting": read_forecast_manifest(
                self.root
            ),
        }

    def status(self):

        manifests = self.manifests()

        return {
            name: {
                "status": (
                    manifest.get("status", "unknown")
                    if manifest
                    else "not_started"
                ),

                "run_id": (
                    manifest.get("run_id")
                    if manifest
                    else None
                ),

                "blockers": (
                    manifest.get("blockers", [])
                    if manifest
                    else []
                ),

                "finished_at": (
                    manifest.get("finished_at")
                    if manifest
                    else None
                ),
            }

            for name, manifest in manifests.items()
        }

    def artifact(self, manifest, name):

        if (
            not manifest
            or manifest.get("status") not in USABLE
        ):

            raise AnalyticsUnavailable(
                "Usable analytical artifacts required"
            )

        metadata = manifest.get(
            "artifacts", {}
        ).get(name)

        if metadata is None:

            raise AnalyticsUnavailable(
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

        return str(path)

    def demand_source(self, run_id=None):

        manifests = self.manifests()

        cleaning = manifests["cleaning"]
        anomalies = manifests["anomalies"]

        if (
            not cleaning
            or cleaning.get("status") not in USABLE
            or not anomalies
            or anomalies.get("status") not in USABLE
        ):

            raise AnalyticsUnavailable(
                "Complete WS1 and WS2 first"
            )

        if anomalies.get("upstream_run_id") != (
            cleaning.get("run_id")
        ):

            raise AnalyticsUnavailable(
                "Demand artifact lineage mismatch"
            )

        if (
            run_id is not None
            and anomalies["run_id"] != run_id
        ):

            raise AnalyticsUnavailable(
                "Demand run changed; refresh dashboard"
            )

        path = self.artifact(
            anomalies,
            "clean/demand_unconstrained.parquet",
        )

        return path, anomalies

    @staticmethod
    def connect():

        return duckdb.connect(
            ":memory:",
            config={
                "memory_limit": "2GB",
                "threads": "4",
            },
        )

    @staticmethod
    def records(cursor):

        return json.loads(
            cursor.df().to_json(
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
        date_column="Date",
    ):

        if date_column not in {
            "Date",
            "Target_Date",
        }:

            raise ValueError(
                "Invalid analytical date column"
            )

        if (
            start is not None
            and end is not None
            and start > end
        ):

            raise ValueError(
                "Invalid analytical date range"
            )

        clauses = []
        params = []

        for column, value in [
            ("SKU_ID", sku),
            ("Region", region),
            ("Product_Family", family),
        ]:

            if value is not None:

                if not isinstance(value, str):
                    raise ValueError(
                        "Filter must be a string"
                    )

                clauses.append(
                    f'"{column}" = ?'
                )

                params.append(value)

        if start is not None:

            clauses.append(
                f'"{date_column}" >= ?'
            )

            params.append(start)

        if end is not None:

            clauses.append(
                f'"{date_column}" <= ?'
            )

            params.append(end)

        return clauses, params

    def historical_relation(
        self,
        db,
        path,
        filters,
    ):

        clauses, params = self.filters(
            **filters
        )

        # Structural periods are not missing
        # active-product demand observations.

        condition = [
            "COALESCE(row_status, '') "
            "<> 'structural_zero'",

            "COALESCE(row_status, '') "
            "<> 'structural'",
            *clauses,
        ]

        where = " AND ".join(
            condition
        )

        db.execute(
            f"""
            CREATE TEMP TABLE demand AS

            SELECT
                CAST("Date" AS DATE) AS "Date",
                SKU_ID,
                Region,
                Product_Family,

                Units_Observed,
                Demand_Unconstrained,

                Demand_Adjustment,
                demand_method,
                row_status,

                final_anomaly_detected,
                final_anomaly,
                final_resolution

            FROM read_parquet(?)

            WHERE {where}
            """,

            [path, *params],
        )

    def dimensions(
        self,
        run_id=None,
        family=None,
        region=None,
    ):

        path, manifest = self.demand_source(
            run_id
        )

        conditions, params = self.filters(
            family=family,
            region=region,
        )

        where = (
            " WHERE "
            + " AND ".join(conditions)
            if conditions
            else ""
        )

        output = {}

        with self.connect() as db:

            for column in [
                "SKU_ID",
                "Region",
                "Product_Family",
            ]:

                output[column] = [
                    row[0]

                    for row in db.execute(
                        f"""
                        SELECT DISTINCT "{column}"
                        FROM read_parquet(?)
                        {where}
                        ORDER BY "{column}"
                        """,

                        [path, *params],
                    ).fetchall()

                    if row[0] is not None
                ]

            dates = self.records(
                db.execute(
                    """
                    SELECT
                        MIN("Date") AS start,
                        MAX("Date") AS end
                    FROM read_parquet(?)
                    """,

                    [path],
                )
            )[0]

        return {
            **output,
            **dates,
            "run_id": manifest["run_id"],
        }

    def summary(
        self,
        run_id=None,
        **filters,
    ):

        path, manifest = self.demand_source(
            run_id
        )

        with self.connect() as db:

            self.historical_relation(
                db,
                path,
                filters,
            )

            result = self.records(
                db.execute(
                    """
                    SELECT

                        COUNT(*) AS observations,

                        COUNT(DISTINCT SKU_ID)
                            AS sku_count,

                        COUNT(DISTINCT Region)
                            AS region_count,

                        COUNT(DISTINCT Product_Family)
                            AS family_count,

                        COUNT(Demand_Unconstrained)
                            AS known_demand_rows,

                        COUNT(*) -
                        COUNT(Demand_Unconstrained)
                            AS unknown_demand_rows,

                        COUNT(Demand_Unconstrained)
                        / NULLIF(COUNT(*), 0)::DOUBLE
                            AS demand_coverage,

                        SUM(Units_Observed)
                            AS observed_known_units,

                        SUM(Demand_Unconstrained)
                            AS demand_known_units,

                        CASE
                            WHEN COUNT(*) > 0
                            AND COUNT(Demand_Unconstrained)
                                = COUNT(*)
                            THEN SUM(Demand_Unconstrained)
                            ELSE NULL
                        END AS complete_demand_units,

                        SUM(Demand_Adjustment)
                            AS net_demand_adjustment,

                        COUNT(*) FILTER (
                            WHERE Demand_Adjustment IS NOT NULL
                        ) AS adjustment_rows,

                        COUNT(*) FILTER (
                            WHERE final_anomaly_detected
                                = TRUE
                        ) AS anomaly_rows,

                        COUNT(*) FILTER (
                            WHERE final_resolution
                                = 'confirmed_stockout'
                        ) AS confirmed_stockout_rows,

                        MIN("Date") AS start,
                        MAX("Date") AS end

                    FROM demand
                    """
                )
            )[0]

        return {
            "run_id": manifest["run_id"],
            "status": manifest["status"],
            **result,
        }

    def monthly(
        self,
        run_id=None,
        **filters,
    ):

        path, manifest = self.demand_source(
            run_id
        )

        with self.connect() as db:

            self.historical_relation(
                db,
                path,
                filters,
            )

            rows = self.records(
                db.execute(
                    """
                    SELECT

                        "Date",

                        COUNT(*) AS observations,

                        COUNT(Demand_Unconstrained)
                            AS known_rows,

                        COUNT(*) -
                        COUNT(Demand_Unconstrained)
                            AS unknown_rows,

                        SUM(Units_Observed)
                            AS observed_known_units,

                        SUM(Demand_Unconstrained)
                            AS demand_known_units,

                        CASE
                            WHEN COUNT(Units_Observed)
                                = COUNT(*)
                            THEN SUM(Units_Observed)
                            ELSE NULL
                        END AS observed_units,

                        CASE
                            WHEN COUNT(Demand_Unconstrained)
                                = COUNT(*)
                            THEN SUM(Demand_Unconstrained)
                            ELSE NULL
                        END AS demand_units,

                        SUM(Demand_Adjustment)
                            AS adjustment_units,

                        COUNT(*) FILTER (
                            WHERE final_anomaly_detected
                                = TRUE
                        ) AS anomaly_rows

                    FROM demand

                    GROUP BY "Date"
                    ORDER BY "Date"
                    """
                )
            )

        return {
            "run_id": manifest["run_id"],
            "items": rows,
        }

    def contributions(
        self,
        dimension="Product_Family",
        run_id=None,
        limit=20,
        **filters,
    ):

        allowed = {
            "SKU_ID",
            "Region",
            "Product_Family",
        }

        if dimension not in allowed:

            raise ValueError(
                "Invalid contribution dimension"
            )

        if not 1 <= limit <= 100:

            raise ValueError(
                "Invalid contribution limit"
            )

        path, manifest = self.demand_source(
            run_id
        )

        with self.connect() as db:

            self.historical_relation(
                db,
                path,
                filters,
            )

            rows = self.records(
                db.execute(
                    f"""
                    WITH grouped AS (

                        SELECT
                            COALESCE(
                                "{dimension}",
                                'unknown'
                            ) AS name,

                            SUM(Demand_Unconstrained)
                                AS known_units,

                            COUNT(*) AS observations,

                            COUNT(Demand_Unconstrained)
                                AS known_rows

                        FROM demand

                        GROUP BY 1
                    ),

                    totals AS (

                        SELECT
                            SUM(known_units)
                                AS total_known_units
                        FROM grouped
                    )

                    SELECT

                        grouped.*,

                        known_units * 100.0 /
                        NULLIF(total_known_units, 0)
                            AS known_demand_share_pct,

                        known_rows /
                        NULLIF(observations, 0)::DOUBLE
                            AS coverage

                    FROM grouped
                    CROSS JOIN totals

                    ORDER BY
                        known_units DESC NULLS LAST,
                        name

                    LIMIT ?
                    """,

                    [limit],
                )
            )

        return {
            "run_id": manifest["run_id"],
            "dimension": dimension,
            "items": rows,
        }

    def seasonality(
        self,
        run_id=None,
        **filters,
    ):

        path, manifest = self.demand_source(
            run_id
        )

        with self.connect() as db:

            self.historical_relation(
                db,
                path,
                filters,
            )

            rows = self.records(
                db.execute(
                    """
                    WITH monthly AS (

                        SELECT
                            "Date",

                            CASE
                                WHEN COUNT(Demand_Unconstrained)
                                    = COUNT(*)
                                THEN SUM(Demand_Unconstrained)
                                ELSE NULL
                            END AS total

                        FROM demand

                        GROUP BY "Date"
                    )

                    SELECT

                        MONTH("Date") AS calendar_month,

                        AVG(total)
                            AS average_monthly_demand,

                        COUNT(total)
                            AS complete_months,

                        COUNT(*)
                            AS available_calendar_months

                    FROM monthly

                    GROUP BY 1
                    ORDER BY 1
                    """
                )
            )

        return {
            "run_id": manifest["run_id"],
            "items": rows,
        }

    def growth(
        self,
        run_id=None,
        **filters,
    ):

        path, manifest = self.demand_source(
            run_id
        )

        with self.connect() as db:

            self.historical_relation(
                db,
                path,
                filters,
            )

            # Match each SKU-region with its
            # corresponding prior-year observation.

            rows = self.records(
                db.execute(
                    """
                    WITH paired AS (

                        SELECT

                            current."Date",

                            current.Demand_Unconstrained
                                AS current_demand,

                            previous.Demand_Unconstrained
                                AS prior_demand

                        FROM demand AS current

                        LEFT JOIN demand AS previous

                            ON current.SKU_ID
                                = previous.SKU_ID

                            AND current.Region
                                = previous.Region

                            AND previous."Date"
                                = current."Date"
                                  - INTERVAL '1 year'
                    ),

                    comparable AS (

                        SELECT

                            "Date",

                            COUNT(*) AS total_rows,

                            COUNT(*) FILTER (
                                WHERE current_demand
                                    IS NOT NULL

                                AND prior_demand
                                    IS NOT NULL
                            ) AS comparable_rows,

                            SUM(current_demand) FILTER (
                                WHERE current_demand
                                    IS NOT NULL

                                AND prior_demand
                                    IS NOT NULL
                            ) AS current_units,

                            SUM(prior_demand) FILTER (
                                WHERE current_demand
                                    IS NOT NULL

                                AND prior_demand
                                    IS NOT NULL
                            ) AS previous_units

                        FROM paired
                        GROUP BY "Date"
                    )

                    SELECT

                        *,

                        100.0 *
                        (current_units - previous_units)
                        / NULLIF(previous_units, 0)
                            AS yoy_growth_pct,

                        comparable_rows
                        / NULLIF(total_rows, 0)::DOUBLE
                            AS comparison_coverage

                    FROM comparable

                    ORDER BY "Date"
                    """
                )
            )

        return {
            "run_id": manifest["run_id"],
            "items": rows,
        }

    def outlook(
        self,
        run_id=None,
        sku=None,
        region=None,
        family=None,
    ):

        _, demand = self.demand_source(
            run_id
        )

        manifests = self.manifests()

        forecast = manifests["forecasting"]

        if (
            not forecast
            or forecast.get("status") not in USABLE
        ):

            return {
                "available": False,
                "reason": "Forecast artifacts unavailable",
                "items": [],
            }

        if forecast.get(
            "upstream_runs", {}
        ).get("anomalies") != demand["run_id"]:

            return {
                "available": False,
                "reason": "Forecast lineage mismatch",
                "items": [],
            }

        for stage in [
            "cleaning",
            "features",
            "backtesting",
        ]:

            current = manifests[stage]

            if (
                not current
                or current.get("status") not in USABLE

                or forecast.get(
                    "upstream_runs", {}
                ).get(stage) != current.get("run_id")
            ):

                return {
                    "available": False,
                    "reason": "Upstream forecast run changed",
                    "items": [],
                }

        path = self.artifact(
            forecast,
            "forecasts/forecast_p10_p50_p90.parquet",
        )

        clauses, params = self.filters(
            sku=sku,
            region=region,
            family=family,
            date_column="Target_Date",
        )

        where = (
            " WHERE "
            + " AND ".join(clauses)
            if clauses
            else ""
        )

        with self.connect() as db:

            rows = self.records(
                db.execute(
                    f"""
                    SELECT

                        Target_Date AS "Date",

                        CASE
                            WHEN COUNT(Point_Forecast)
                                = COUNT(*)
                            THEN SUM(Point_Forecast)
                            ELSE NULL
                        END AS forecast_units,

                        COUNT(*) AS series_count,

                        COUNT(Point_Forecast)
                            AS available_series,

                        CASE
                            WHEN COUNT(*) = 1
                            THEN MAX(P10)
                            ELSE NULL
                        END AS P10,

                        CASE
                            WHEN COUNT(*) = 1
                            THEN MAX(P90)
                            ELSE NULL
                        END AS P90

                    FROM read_parquet(?)

                    {where}

                    GROUP BY Target_Date

                    ORDER BY Target_Date
                    """,

                    [path, *params],
                )
            )

        return {
            "available": True,

            "run_id": forecast["run_id"],

            "provisional": not forecast.get(
                "ready_for_production",
                False,
            ),

            "items": rows,
        }


analytics_service = AnalyticsService()
