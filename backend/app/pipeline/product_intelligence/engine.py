
from pathlib import Path

import pandas as pd
import yaml

from app.core.config import settings

from app.pipeline.product_intelligence.contracts import (
    month_start,
    prepare_history,
)

from app.pipeline.product_intelligence.demand_trends import (
    DemandTrendEngine,
)

from app.pipeline.product_intelligence.lifecycle import (
    LifecycleIntelligence,
)

from app.pipeline.product_intelligence.transitions import (
    ProductTransitionEngine,
)

from app.pipeline.product_intelligence.stockout_analytics import (
    StockoutAnalytics,
)


class ProductIntelligenceEngine:

    def __init__(
        self,
        config=None,
        config_path=None,
    ):

        if config is None:

            path = Path(
                config_path
                or settings.BASE_DIR
                / "config"
                / "product_intelligence.yaml"
            )

            config = yaml.safe_load(
                path.read_text(encoding="utf-8")
            )

        self.config = config

        self.lifecycle = LifecycleIntelligence(
            **config.get("lifecycle", {})
        )

        self.trends = DemandTrendEngine(
            **config.get("trends", {})
        )

        self.transitions = ProductTransitionEngine(
            **config.get("transitions", {})
        )

        self.stockouts = StockoutAnalytics(
            **config.get("stockouts", {})
        )

    @staticmethod
    def build_review_queue(frame):

        records = []

        for row in frame.to_dict(
            orient="records"
        ):

            signals = []

            stage = row.get(
                "lifecycle_stage"
            )

            behavior = row.get(
                "demand_behavior"
            )

            if stage == "approaching_eol":

                signals.append((

                    "approaching_eol",

                    "high",

                    "Review phase-out demand and inventory",
                ))

            if stage == "post_eol":

                signals.append((

                    "post_eol",

                    "high",

                    "Review product discontinuation exposure",
                ))

            if row.get("metadata_status") in {

                "conflicting_history",

                "invalid_master",
            }:

                signals.append((

                    "master_data_conflict",

                    "high",

                    "Validate launch and EOL metadata",
                ))

            if behavior == "decline":

                signals.append((

                    "declining_demand",

                    "medium",

                    "Review seasonal demand decline and "
                    "potential supply constraints",
                ))

            if behavior == "growth":

                signals.append((

                    "growing_demand",

                    "review",

                    "Review future demand and replenishment",
                ))

            if (
                row.get("confirmed_stockout_rows", 0)
                > 0
            ):

                signals.append((

                    "historical_stockout",

                    "medium",

                    "Review historical supply constraint evidence",
                ))

            for code, priority, action in signals:

                records.append({

                    "SKU_ID": row["SKU_ID"],

                    "Region": row["Region"],

                    "signal": code,

                    "priority": priority,

                    "recommended_review": action,

                    "automatic_action": False,
                })

        columns = [
            "SKU_ID",
            "Region",
            "signal",
            "priority",
            "recommended_review",
            "automatic_action",
        ]

        result = pd.DataFrame(
            records,
            columns=columns,
        )

        if result.empty:
            return result

        priority = {
            "high": 0,
            "medium": 1,
            "review": 2,
        }

        result["_rank"] = (
            result["priority"].map(priority)
        )

        return result.sort_values(
            ["_rank", "SKU_ID", "Region", "signal"]
        ).drop(
            columns="_rank"
        ).reset_index(drop=True)

    def run(
        self,
        master,
        history,
        as_of,
        unresolved=None,
        master_contracts_confirmed=False,
    ):

        limits = self.config.get(
            "limits",
            {},
        )

        if len(history) > limits.get(
            "maximum_history_rows",
            2000000,
        ):
            raise ValueError(
                "Product history row limit exceeded"
            )

        if len(master) > limits.get(
            "maximum_master_rows",
            10000,
        ):
            raise ValueError(
                "Product master row limit exceeded"
            )

        origin = month_start(as_of)

        history = prepare_history(history)

        history = history.loc[
            history["Date"].le(origin)
        ].copy()

        if history.empty:

            raise ValueError(
                "No historical demand available at origin"
            )

        if master.empty:

            raise ValueError(
                "Product master is empty"
            )

        lifecycle = self.lifecycle.run(

            master,

            origin,

            unresolved=unresolved,

            contracts_confirmed=(
                master_contracts_confirmed
            ),
        )

        trends = self.trends.run(

            history,

            origin,
        )

        stockouts = self.stockouts.run(
            history
        )

        transition = self.transitions.run(

            master,

            history,

            origin,

            contracts_confirmed=(
                master_contracts_confirmed
            ),
        )

        portfolio = trends.merge(

            lifecycle,

            on="SKU_ID",

            how="left",

            validate="many_to_one",
        )

        for column in [

            "lifecycle_stage",

            "reported_lifecycle_stage",

            "metadata_status",
        ]:

            portfolio[column] = (
                portfolio[column].fillna("unknown")
            )

        portfolio["master_metadata_verified"] = (
            portfolio["master_metadata_verified"]
            .eq(True)
        )

        stockout_metrics = stockouts["series"][
            [
                "SKU_ID",

                "Region",

                "confirmed_stockout_rows",

                "unknown_demand_rows",

                "accounting_lost_sales_units",

                "accounting_net_adjustment",
            ]
        ]

        portfolio = portfolio.merge(

            stockout_metrics,

            on=["SKU_ID", "Region"],

            how="left",

            validate="one_to_one",
        )

        queue = self.build_review_queue(
            portfolio
        )

        summary = {

            "as_of": str(origin.date()),

            "master_products": len(lifecycle),

            "represented_products": int(
                portfolio["SKU_ID"].nunique()
            ),

            "represented_series": len(portfolio),

            "verified_master_products": int(
                lifecycle["master_metadata_verified"]
                .sum()
            ),

            "master_metadata_confirmed":
                bool(master_contracts_confirmed),

            "lifecycle_counts": {

                str(key): int(value)

                for key, value in (

                    lifecycle["lifecycle_stage"]
                    .value_counts()
                    .items()
                )
            },

            "demand_behavior_counts": {

                str(key): int(value)

                for key, value in (

                    portfolio["demand_behavior"]
                    .value_counts()
                    .items()
                )
            },

            "transition_records":
                len(transition),

            "review_signals":
                len(queue),

            "high_priority_signals": int(
                queue["priority"].eq("high").sum()
            ),

            "production_ready": False,

            "automatic_actions": False,
        }

        return {

            "summary": summary,

            "lifecycle": lifecycle,

            "portfolio": portfolio,

            "transitions": transition,

            "review_queue": queue,

            "stockouts": stockouts,

            "warnings": [

                "Demand behavior is descriptive, "
                "not a discontinuation prediction",

                "Observed-demand proxies may contain "
                "unidentified supply constraints",

                "Product migration causality not established",

                "Operational inventory actions require "
                "separate verification",
            ],
        }
