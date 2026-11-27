
import pandas as pd

from app.pipeline.features.lifecycle import (
    LifecycleFeatures,
)

from app.pipeline.product_intelligence.contracts import (
    month_start,
    prepare_identifiers,
    require_columns,
)


CONFLICT_STATUSES = {
    "pre_launch_review",
    "post_eol_review",
    "possible_master_eol_error",
    "invalid_master",
    "missing_master",
}


class LifecycleIntelligence:

    def __init__(
        self,
        cold_start_months=6,
        mature_product_months=24,
        eol_warning_months=6,
    ):

        self.options = {
            "cold_start_months": cold_start_months,
            "mature_product_months": mature_product_months,
            "eol_warning_months": eol_warning_months,
        }

    def run(
        self,
        master,
        as_of,
        unresolved=None,
        contracts_confirmed=False,
    ):

        require_columns(master, {"SKU_ID"})

        master = prepare_identifiers(
            master.copy(deep=True),
            ["SKU_ID"],
        )

        if master["SKU_ID"].duplicated().any():
            raise ValueError(
                "Duplicate product master identifiers"
            )

        origin = month_start(as_of)

        conflicted = set()

        if unresolved is not None and not unresolved.empty:

            require_columns(
                unresolved,
                {"SKU_ID", "_lifecycle_status"},
            )

            conflicted = set(
                unresolved.loc[
                    unresolved["_lifecycle_status"].isin(
                        CONFLICT_STATUSES
                    ),
                    "SKU_ID",
                ].astype("string")
            )

        records = []

        # Reuse the existing lifecycle feature implementation.
        # Process each product independently so one invalid
        # master record does not hide every valid product.
        for _, row in master.iterrows():

            sku = row["SKU_ID"]

            feature_engine = LifecycleFeatures(
                master_availability_confirmed=True,
                **self.options,
            )

            snapshot = pd.DataFrame({
                "SKU_ID": [sku],
                "Origin": [origin],
            })

            record = {
                "SKU_ID": sku,

                "Product_Family": row.get(
                    "Product_Family",
                    pd.NA,
                ),

                "Predecessor_SKU": row.get(
                    "Predecessor_SKU",
                    pd.NA,
                ),

                "reported_lifecycle_stage": "unknown",

                "lifecycle_stage": "unknown",

                "lifecycle_age_months": None,

                "lifecycle_months_to_eol": None,

                "launch_date": None,
                "eol_date": None,

                "master_conflict": sku in conflicted,

                "master_metadata_verified": False,

                "metadata_status": "unverified",

                "review_required": True,
            }

            try:

                values = feature_engine.transform(
                    snapshot,
                    row.to_frame().T,
                ).iloc[0]

            except (ValueError, TypeError):

                record["metadata_status"] = (
                    "invalid_master"
                )

                records.append(record)
                continue

            def date_value(value):

                return (
                    str(value.date())
                    if pd.notna(value)
                    else None
                )

            def month_value(value):

                return (
                    int(value)
                    if pd.notna(value)
                    else None
                )

            record.update({

                "reported_lifecycle_stage":
                    values["lifecycle_stage"],

                "launch_date":
                    date_value(values["_launch"]),

                "eol_date":
                    date_value(values["_eol"]),
            })

            if sku in conflicted:

                record["metadata_status"] = (
                    "conflicting_history"
                )

            elif pd.isna(values["_launch"]):

                record["metadata_status"] = (
                    "missing_launch_date"
                )

            elif not contracts_confirmed:

                record["metadata_status"] = (
                    "unverified"
                )

            else:

                record.update({

                    "lifecycle_stage":
                        values["lifecycle_stage"],

                    "lifecycle_age_months":
                        month_value(
                            values["lifecycle_age_months"]
                        ),

                    "lifecycle_months_to_eol":
                        month_value(
                            values["lifecycle_months_to_eol"]
                        ),

                    "master_metadata_verified": True,

                    "metadata_status": "verified",

                    "review_required":
                        values["lifecycle_stage"] in {
                            "approaching_eol",
                            "post_eol",
                        },
                })

            records.append(record)

        return pd.DataFrame(records)
