
from app.pipeline.procurement.planning_contracts import (
    ProcurementPlanRequest,
)


class InventorySourceAdapter:

    def __init__(self, config=None):

        self.config = config or {}

    def prepare(self, request):

        if not isinstance(
            request,
            ProcurementPlanRequest,
        ):

            request = (
                ProcurementPlanRequest.model_validate(
                    request
                )
            )

        planning = self.config.get(
            "planning", {}
        )

        if not planning.get(
            "allow_manual_inventory_inputs",
            True,
        ):

            raise ValueError(
                "Manual inventory inputs disabled"
            )

        maximum = planning.get(
            "maximum_batch_records",
            1000,
        )

        if len(request.records) > maximum:

            raise ValueError(
                "Procurement batch limit exceeded"
            )

        records = list(
            request.records
        )

        return {

            "records": records,

            "metadata": {

                "source":
                    "planner_supplied",

                "reference":
                    request.input_reference,

                "planning_date":
                    str(request.planning_date),

                "record_count":
                    len(records),

                "operational_inputs_verified":
                    False,

                "inventory_freshness_verified":
                    False,

                "automatic_purchase_order":
                    False,
            },
        }
