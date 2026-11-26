
import numpy as np
import pandas as pd

from app.pipeline.forecasting.validation import (
    validate_probabilistic,
)


VALUE_COLUMNS = [
    "Point_Forecast",
    "P10",
    "P50",
    "P90",
]


class LifecycleConstraints:

    def __init__(
        self,
        contracts_confirmed=False,
        enforce_prelaunch_zero=False,
        enforce_post_eol_zero=False,
    ):

        self.confirmed = contracts_confirmed

        self.prelaunch = (
            enforce_prelaunch_zero
        )

        self.post_eol = (
            enforce_post_eol_zero
        )

    def apply(
        self,
        forecasts,
        master=None,
    ):

        validate_probabilistic(
            forecasts
        )

        result = forecasts.copy()

        result["Original_Point_Forecast"] = (
            result["Point_Forecast"]
        )

        result["Lifecycle_Constraint"] = (
            "not_applied"
        )

        result["Lifecycle_Fixed_Zero"] = False

        if not self.confirmed:

            result["Lifecycle_Constraint"] = (
                "unverified_contract"
            )

            return result

        if master is None:

            raise ValueError(
                "Verified lifecycle master required"
            )

        columns = [
            "SKU_ID",
            "Launch_Date",
            "EOL_Date",
            "Available_Date",
        ]

        metadata = master[
            columns
        ].copy()

        metadata["SKU_ID"] = (
            metadata["SKU_ID"]
            .astype("string")
            .str.strip()
        )

        if (
            metadata["SKU_ID"].isna().any()

            or metadata.duplicated(
                "SKU_ID"
            ).any()
        ):

            raise ValueError(
                "Invalid lifecycle master keys"
            )

        for column in columns[1:]:

            metadata[column] = (
                pd.to_datetime(
                    metadata[column],
                    errors="raise",
                )
                .dt.to_period("M")
                .dt.to_timestamp()
            )

        invalid = (
            metadata["Launch_Date"].notna()

            & metadata["EOL_Date"].notna()

            & metadata["Launch_Date"].gt(
                metadata["EOL_Date"]
            )
        )

        if invalid.any():

            raise ValueError(
                "Invalid lifecycle date range"
            )

        metadata = metadata.rename(
            columns={
                "Launch_Date": "_constraint_launch",

                "EOL_Date": "_constraint_eol",

                "Available_Date":
                    "_constraint_available",
            }
        )

        result = result.merge(
            metadata,

            on="SKU_ID",

            how="left",

            validate="many_to_one",
        )

        origin = pd.to_datetime(
            result["Origin"]
        )

        target = pd.to_datetime(
            result["Target_Date"]
        )

        known = (
            result[
                "_constraint_available"
            ].notna()

            & result[
                "_constraint_available"
            ].le(origin)
        )

        result.loc[
            ~known,
            "Lifecycle_Constraint",
        ] = "metadata_unavailable_at_origin"

        prelaunch = (
            known

            & result[
                "_constraint_launch"
            ].notna()

            & target.lt(
                result["_constraint_launch"]
            )
        )

        post_eol = (
            known

            & result[
                "_constraint_eol"
            ].notna()

            & target.gt(
                result["_constraint_eol"]
            )
        )

        fixed = pd.Series(
            False,
            index=result.index,
        )

        if self.prelaunch:

            fixed |= prelaunch

            result.loc[
                prelaunch,
                "Lifecycle_Constraint",
            ] = "verified_prelaunch_zero"

        if self.post_eol:

            fixed |= post_eol

            result.loc[
                post_eol,
                "Lifecycle_Constraint",
            ] = "verified_post_eol_zero"

        result.loc[
            fixed,
            VALUE_COLUMNS,
        ] = 0.0

        result.loc[
            fixed,
            "Point_Method",
        ] = "verified_structural_zero"

        result.loc[
            fixed,
            "Quantile_Method",
        ] = "verified_structural_zero"

        if "Zero_Probability" in result:

            result.loc[
                fixed,
                "Zero_Probability",
            ] = 1.0

        result[
            "Lifecycle_Fixed_Zero"
        ] = fixed

        result = result.drop(
            columns=[
                "_constraint_launch",
                "_constraint_eol",
                "_constraint_available",
            ]
        )

        validate_probabilistic(result)

        return result
