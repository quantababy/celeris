
from pathlib import Path

import yaml

from app.core.config import settings

from app.pipeline.procurement.contracts import (
    ProcurementRequest,
)

from app.pipeline.procurement.lead_time_demand import (
    LeadTimeDemand,
)

from app.pipeline.procurement.safety_stock import (
    calculate_safety_stock,
)

from app.pipeline.procurement.reorder_policy import (
    evaluate_reorder_policy,
)

from app.pipeline.procurement.order_quantity import (
    constrain_order,
)

from app.pipeline.procurement.inventory_risk import (
    evaluate_inventory_risk,
)


class ProcurementEngine:

    def __init__(
        self,
        forecasts,
        config=None,
        config_path=None,
    ):

        if config is None:

            path = Path(

                config_path

                or settings.BASE_DIR
                / "config"
                / "procurement.yaml"
            )

            config = yaml.safe_load(

                path.read_text(
                    encoding="utf-8"
                )
            )

        self.config = config

        limits = config.get(
            "limits", {}
        )

        self.maximum_inventory_records = (
            limits.get(
                "maximum_inventory_records",
                10000,
            )
        )

        self.maximum_forecast_rows = (
            limits.get(
                "maximum_forecast_rows",
                100000,
            )
        )

        self.maximum_order_units = (
            limits.get(
                "maximum_order_units",
                2147483647,
            )
        )

        self.minimum_error_observations = (
            config.get(
                "uncertainty", {}
            ).get(
                "minimum_error_observations",
                30,
            )
        )

        if len(forecasts) > (
            self.maximum_forecast_rows
        ):

            raise ValueError(
                "Forecast row limit exceeded"
            )

        self.demand = LeadTimeDemand(
            forecasts
        )

    def run(self, request):

        if not isinstance(
            request,
            ProcurementRequest,
        ):

            request = ProcurementRequest.model_validate(
                request
            )

        inventory = request.inventory

        supplier = request.supplier

        safety = request.safety_stock

        limits = self.config.get(
            "limits", {}
        )

        if supplier.lead_time_days > limits.get(
            "maximum_lead_time_days", 365
        ):

            raise ValueError(
                "Lead time exceeds configured limit"
            )

        if supplier.review_days > limits.get(
            "maximum_review_days", 180
        ):

            raise ValueError(
                "Review period exceeds configured limit"
            )

        lead_days = (
            supplier.lead_time_days
        )

        coverage_days = (

            lead_days

            + supplier.review_days
        )

        lead_demand = self.demand.estimate(

            inventory.sku,

            inventory.region,

            inventory.as_of,

            lead_days,
        )

        coverage_demand = self.demand.estimate(

            inventory.sku,

            inventory.region,

            inventory.as_of,

            coverage_days,
        )

        lead_safety = calculate_safety_stock(

            safety,

            lead_days,

            self.minimum_error_observations,
        )

        coverage_safety = calculate_safety_stock(

            safety,

            coverage_days,

            self.minimum_error_observations,
        )

        policy = evaluate_reorder_policy(

            inventory.inventory_position,

            lead_demand["demand_units"],

            coverage_demand["demand_units"],

            lead_safety["units"],

            coverage_safety["units"],
        )

        order = constrain_order(

            policy["raw_order_quantity"],

            supplier,

            system_maximum=self.maximum_order_units,
        )

        risk = evaluate_inventory_risk(

            inventory,

            lead_demand,

            policy,

            order,
        )

        return {

            "sku": inventory.sku,

            "region": inventory.region,

            "as_of": str(inventory.as_of),

            "inventory":
                inventory.model_dump(mode="json"),

            "supplier":
                supplier.model_dump(mode="json"),

            "lead_time_demand":
                lead_demand,

            "coverage_demand":
                coverage_demand,

            "lead_time_safety_stock":
                lead_safety,

            "coverage_safety_stock":
                coverage_safety,

            "policy":
                policy,

            "order":
                order,

            "risk":
                risk,

            "production_ready": False,

            "automatic_purchase_order": False,

            "warnings": [

                "Monthly demand allocated uniformly by calendar day",

                "Inbound delivery timing not verified",

                "Safety stock assumptions do not guarantee service level",

                "Recommendation requires planner approval",
            ],
        }

    def batch(self, requests):

        if len(requests) > (
            self.maximum_inventory_records
        ):

            raise ValueError(
                "Inventory record limit exceeded"
            )

        validated = [

            request

            if isinstance(
                request,
                ProcurementRequest,
            )

            else ProcurementRequest.model_validate(
                request
            )

            for request in requests
        ]

        keys = [

            (

                item.inventory.sku,

                item.inventory.region,

                item.inventory.as_of,
            )

            for item in validated
        ]

        if len(keys) != len(set(keys)):

            raise ValueError(
                "Duplicate inventory planning keys"
            )

        results = [

            self.run(item)

            for item in validated
        ]

        available = [

            result

            for result in results

            if result["order"]["available"]
        ]

        known_order_units = sum(

            result["order"]["recommended_units"]

            for result in available
        )

        costs = {}

        for result in available:

            order = result["order"]

            if order["estimated_cost"] is None:

                continue

            currency = order["currency"]

            costs[currency] = (

                costs.get(currency, 0.0)

                + order["estimated_cost"]
            )

        return {

            "summary": {

                "inventory_records":
                    len(results),

                "available_recommendations":
                    len(available),

                "unavailable_recommendations":
                    len(results) - len(available),

                "known_recommended_units":
                    known_order_units,

                "complete_recommended_units": (

                    known_order_units

                    if results
                    and len(available) == len(results)

                    else None
                ),

                "high_priority_records": sum(

                    result["risk"]["priority"] == "high"

                    for result in results
                ),

                "replenishment_records": sum(

                    (

                        result["order"]["recommended_units"]

                        or 0

                    ) > 0

                    for result in available
                ),

                "known_estimated_cost_by_currency":
                    costs,

                "costed_records": sum(

                    result["order"]["estimated_cost"]
                    is not None

                    for result in available
                ),

                "production_ready": False,
            },

            "items": results,
        }
