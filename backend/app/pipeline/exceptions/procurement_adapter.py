
from uuid import UUID

from app.pipeline.exceptions.adapter_base import (
    ExceptionAdapter,
    optional_text,
    optional_date,
    optional_number,
    measurement,
    record_reference,
)

from app.pipeline.exceptions.source_registry import (
    ExceptionSourceIntegrityError,
    ExceptionSourceUnavailable,
)


ARTIFACT = "recommendations.parquet"

KEYS = [
    "sku",
    "region",
    "as_of",
]

REQUIRED_COLUMNS = (
    *KEYS,

    "backorders",

    "forecast_coverage",

    "inventory_position",

    "raw_order_quantity",

    "recommended_units",

    "unfulfilled_units",

    "estimated_cost",

    "currency",

    "order_status",

    "risk_status",

    "physical_stock_gap",

    "excess_inventory_position",
)


RULES = {

    "existing_backorders": (

        "Existing backorders",

        "high",

        "Review outstanding customer obligations "
        "and validate the inventory snapshot.",
    ),

    "lead_time_physical_stock_exposure": (

        "Lead-time physical stock exposure",

        "high",

        "Review inventory availability and confirmed "
        "inbound delivery dates.",
    ),

    "supplier_constraint": (

        "Supplier replenishment constraint",

        "high",

        "Review supplier capacity, minimum order "
        "quantity and packaging constraints.",
    ),

    "reorder_required": (

        "Replenishment required",

        "medium",

        "Review the proposed replenishment "
        "quantity against the inventory policy.",
    ),

    "insufficient_procurement_evidence": (

        "Insufficient procurement evidence",

        "medium",

        "Confirm forecast coverage and inventory "
        "policy inputs before ordering.",
    ),

    "above_inventory_target": (

        "Inventory above target",

        "low",

        "Review excess inventory against expected "
        "demand and supplier obligations.",
    ),
}


class ProcurementExceptionAdapter:

    def __init__(
        self,
        registry,
        maximum_rows=10000,
    ):

        self.registry = registry

        self.maximum_rows = maximum_rows

    @staticmethod
    def prepare_manifest(manifest):

        if manifest is None:

            raise ExceptionSourceUnavailable(
                "Procurement plan unavailable"
            )

        try:

            identifier = UUID(
                str(manifest["plan_id"])
            ).hex

        except (
            KeyError,
            TypeError,
            ValueError,
            AttributeError,
        ) as error:

            raise ExceptionSourceIntegrityError(
                "Invalid procurement plan ID"
            ) from error

        if manifest.get(
            "automatic_purchase_order"
        ) is not False:

            raise ExceptionSourceIntegrityError(
                "Unsupported procurement action state"
            )

        return {

            **manifest,

            "run_id": identifier,

            # Inventory inputs remain planner supplied.

            "ready_for_production": False,
        }

    @staticmethod
    def positive(value):

        return (
            value is not None
            and value > 0
        )

    def collect(
        self,
        root,
        manifest,
    ):

        manifest = self.prepare_manifest(
            manifest
        )

        planning_date = optional_date(
            manifest.get("planning_date")
        )

        if planning_date is None:

            raise ExceptionSourceIntegrityError(
                "Missing procurement planning date"
            )

        source = manifest.get("source")

        if not isinstance(source, dict):

            raise ExceptionSourceIntegrityError(
                "Missing procurement source context"
            )

        kind = optional_text(
            source.get("kind")
        )

        baseline_id = optional_text(
            source.get("baseline_run_id")
        )

        scenario_id = optional_text(
            source.get("scenario_id")
        )

        if kind not in {

            "baseline",

            "direct_scenario",

            "macro_scenario",
        }:

            raise ExceptionSourceIntegrityError(
                "Unknown procurement source kind"
            )

        if not baseline_id:

            raise ExceptionSourceIntegrityError(
                "Missing procurement baseline reference"
            )

        if (
            kind == "baseline"
            and scenario_id is not None
        ):

            raise ExceptionSourceIntegrityError(
                "Baseline plan cannot reference a scenario"
            )

        if (
            kind != "baseline"
            and not scenario_id
        ):

            raise ExceptionSourceIntegrityError(
                "Scenario plan lacks scenario identity"
            )

        frame, artifact = self.registry.read(

            source="procurement",

            root=root,

            manifest=manifest,

            name=ARTIFACT,

            required_columns=REQUIRED_COLUMNS,

            maximum_rows=self.maximum_rows,
        )

        if frame.empty:

            raise ExceptionSourceIntegrityError(
                "Procurement recommendations are empty"
            )

        if frame[KEYS].isna().any().any():

            raise ExceptionSourceIntegrityError(
                "Missing procurement business keys"
            )

        if frame.duplicated(KEYS).any():

            raise ExceptionSourceIntegrityError(
                "Duplicate procurement planning keys"
            )

        adapter = ExceptionAdapter(
            self.registry,
            artifact,
        )

        signals = []

        affected_rows = 0

        # A plan is an explicit snapshot. Different
        # plans must not silently merge their decisions.

        entity = record_reference(

            plan_id=manifest["run_id"],

            source_kind=kind,

            baseline_run_id=baseline_id,

            scenario_id=scenario_id,
        )

        for row in frame.to_dict(
            orient="records"
        ):

            sku = optional_text(row["sku"])

            region = optional_text(row["region"])

            as_of = optional_date(row["as_of"])

            if (
                not sku

                or not region

                or as_of != planning_date
            ):

                raise ExceptionSourceIntegrityError(
                    "Invalid procurement planning scope"
                )

            backorders = optional_number(
                row["backorders"]
            )

            physical_gap = optional_number(
                row["physical_stock_gap"]
            )

            excess = optional_number(
                row["excess_inventory_position"]
            )

            raw_order = optional_number(
                row["raw_order_quantity"]
            )

            recommended = optional_number(
                row["recommended_units"]
            )

            unfulfilled = optional_number(
                row["unfulfilled_units"]
            )

            coverage = optional_number(
                row["forecast_coverage"]
            )

            position = optional_number(
                row["inventory_position"]
            )

            cost = optional_number(
                row["estimated_cost"]
            )

            currency = optional_text(
                row["currency"]
            )

            order_status = optional_text(
                row["order_status"]
            )

            risk_status = optional_text(
                row["risk_status"]
            )

            if not order_status or not risk_status:

                raise ExceptionSourceIntegrityError(
                    "Missing procurement status"
                )

            for value in (

                backorders,

                physical_gap,

                excess,

                raw_order,

                recommended,

                unfulfilled,

                cost,
            ):

                if value is not None and value < 0:

                    raise ExceptionSourceIntegrityError(
                        "Negative procurement quantity"
                    )

            if backorders is None:

                raise ExceptionSourceIntegrityError(
                    "Missing inventory backorders"
                )

            if (
                coverage is not None
                and not 0 <= coverage <= 1
            ):

                raise ExceptionSourceIntegrityError(
                    "Invalid procurement forecast coverage"
                )

            if cost is not None and not currency:

                raise ExceptionSourceIntegrityError(
                    "Missing procurement currency"
                )

            rules = []

            if self.positive(backorders):

                rules.append((

                    "existing_backorders",

                    (

                        measurement(
                            "backordered_units",
                            backorders,
                        ),
                    ),
                ))

            if self.positive(physical_gap):

                rules.append((

                    "lead_time_physical_stock_exposure",

                    (

                        measurement(
                            "physical_stock_gap",
                            physical_gap,
                        ),
                    ),
                ))

            if order_status in {

                "capacity_constrained",

                "infeasible_supplier_constraints",
            }:

                rules.append((

                    "supplier_constraint",

                    (

                        measurement(
                            "unfulfilled_order_units",
                            unfulfilled,
                        ),

                        measurement(
                            "recommended_order_units",
                            recommended,
                        ),
                    ),
                ))

            if self.positive(raw_order):

                rules.append((

                    "reorder_required",

                    (

                        measurement(
                            "raw_order_quantity",
                            raw_order,
                        ),

                        measurement(
                            "recommended_order_units",
                            recommended,
                        ),

                        measurement(
                            "estimated_order_cost",
                            cost,
                            unit="currency",
                            currency=currency,
                        ) if cost is not None else None,
                    ),
                ))

            if self.positive(excess):

                rules.append((

                    "above_inventory_target",

                    (

                        measurement(
                            "excess_inventory_position",
                            excess,
                        ),

                        measurement(
                            "inventory_position",
                            position,
                        ),
                    ),
                ))

            if (

                risk_status == "insufficient_data"

                or coverage is None

                or coverage < 1.0

                or raw_order is None
            ):

                rules.append((

                    "insufficient_procurement_evidence",

                    (

                        measurement(
                            "forecast_coverage",
                            coverage,
                            unit="ratio",
                        ),
                    ),
                ))

            if rules:

                affected_rows += 1

            reference = record_reference(

                sku=sku,

                region=region,

                as_of=as_of,
            )

            for code, impacts in rules:

                title, severity, review = RULES[code]

                signals.append(

                    adapter.build(

                        signal=code,

                        title=title,

                        description=(

                            f"Procurement plan {kind}; "

                            f"inventory snapshot {as_of}; "

                            f"risk status {risk_status}; "

                            f"order status {order_status}. "

                            "Inventory is planner supplied "

                            "and inbound delivery timing "

                            "is not independently verified."
                        ),

                        recommended_review=review,

                        reference=reference,

                        sku=sku,

                        region=region,

                        period_start=as_of,

                        period_end=as_of,

                        entity_reference=entity,

                        severity=severity,

                        impacts=impacts,

                        business_evidence_verified=False,
                    )
                )

        return {

            "signals": signals,

            "source_rows": len(frame),

            "emitted_signals": len(signals),

            "skipped_rows":
                len(frame) - affected_rows,

            "run_id": artifact.run_id,

            "artifact": ARTIFACT,

            "provisional": artifact.provisional,
        }
