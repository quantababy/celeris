
import numpy as np
import pandas as pd


def month_difference(
    later: pd.Series,
    earlier: pd.Series,
) -> pd.Series:

    return (
        (later.dt.year - earlier.dt.year) * 12
        + later.dt.month
        - earlier.dt.month
    ).astype("Float64")


class LifecycleFeatures:

    def __init__(
        self,
        master_availability_confirmed=False,
        sku_column="SKU_ID",
        launch_column="Launch_Date",
        eol_column="EOL_Date",
        family_column="Product_Family",
        predecessor_column="Predecessor_SKU",
        cold_start_months=6,
        mature_product_months=24,
        eol_warning_months=6,
    ):

        if not (
            0 < cold_start_months
            < mature_product_months
        ):
            raise ValueError(
                "Invalid lifecycle age thresholds"
            )

        if eol_warning_months < 0:
            raise ValueError(
                "Invalid EOL warning threshold"
            )

        self.confirmed = (
            master_availability_confirmed
        )

        self.columns = {
            sku_column: "SKU_ID",
            launch_column: "_launch",
            eol_column: "_eol",
            family_column: "Product_Family",
            predecessor_column: "Predecessor_SKU",
        }

        self.cold = cold_start_months
        self.mature = mature_product_months
        self.warning = eol_warning_months

    def prepare_master(
        self,
        master: pd.DataFrame,
    ) -> pd.DataFrame:

        result = master.rename(
            columns=self.columns
        ).copy()

        if not result.columns.is_unique:
            raise ValueError(
                "Duplicate mapped master columns"
            )

        if "SKU_ID" not in result:
            raise KeyError("SKU_ID")

        result["SKU_ID"] = (
            result["SKU_ID"]
            .astype("string")
            .str.strip()
        )

        if (
            result["SKU_ID"].isna().any()
            or result["SKU_ID"].eq("").any()
            or result["SKU_ID"].duplicated().any()
        ):
            raise ValueError(
                "Invalid or duplicate master SKU"
            )

        for column in ("_launch", "_eol"):

            if column not in result:
                result[column] = pd.NaT

            raw = result[column]

            parsed = pd.to_datetime(
                raw,
                errors="coerce",
                format="ISO8601",
            )

            invalid = (
                raw.notna()
                & raw.astype("string").str.strip().ne("")
                & parsed.isna()
            )

            if invalid.any():
                raise ValueError(
                    f"Invalid master dates: {column}"
                )

            result[column] = (
                parsed.dt.to_period("M")
                .dt.to_timestamp()
            )

        invalid_range = (
            result["_launch"].notna()
            & result["_eol"].notna()
            & result["_eol"].lt(result["_launch"])
        )

        if invalid_range.any():
            raise ValueError(
                "EOL precedes product launch"
            )

        for column in (
            "Product_Family",
            "Predecessor_SKU",
        ):

            if column not in result:
                result[column] = pd.NA

            result[column] = (
                result[column]
                .astype("string")
                .str.strip()
                .replace("", pd.NA)
            )

        return result[
            [
                "SKU_ID",
                "_launch",
                "_eol",
                "Product_Family",
                "Predecessor_SKU",
            ]
        ]

    def transform(
        self,
        snapshots: pd.DataFrame,
        master: pd.DataFrame,
    ) -> pd.DataFrame:

        result = snapshots.copy()

        reference = self.prepare_master(
            master
        )

        result = result.merge(
            reference,
            on="SKU_ID",
            how="left",
            validate="many_to_one",
        )

        origin = pd.to_datetime(
            result["Origin"]
        )

        # A current master snapshot is not automatically
        # a valid historical master snapshot.
        if not self.confirmed:

            result["_launch"] = pd.NaT
            result["_eol"] = pd.NaT
            result["Product_Family"] = pd.NA
            result["Predecessor_SKU"] = pd.NA

        age = month_difference(
            origin,
            result["_launch"],
        )

        until_eol = month_difference(
            result["_eol"],
            origin,
        )

        result["lifecycle_age_months"] = age

        result["lifecycle_months_to_eol"] = (
            until_eol
        )

        result["lifecycle_launch_known"] = (
            result["_launch"]
            .notna()
            .astype("int8")
        )

        result["lifecycle_eol_known"] = (
            result["_eol"]
            .notna()
            .astype("int8")
        )

        status = pd.Series(
            "unknown",
            index=result.index,
            dtype="string",
        )

        status.loc[
            age.ge(0).fillna(False)
        ] = "active"

        status.loc[
            age.ge(self.mature).fillna(False)
        ] = "mature"

        status.loc[
            age.between(
                0, self.cold - 1
            ).fillna(False)
        ] = "launch"

        status.loc[
            until_eol.between(
                0, self.warning
            ).fillna(False)
            & age.ge(0).fillna(False)
        ] = "approaching_eol"

        status.loc[
            until_eol.lt(0).fillna(False)
        ] = "post_eol"

        status.loc[
            age.lt(0).fillna(False)
        ] = "prelaunch"

        result["lifecycle_stage"] = status

        result["lifecycle_is_cold_start"] = (
            age.between(
                0, self.cold - 1
            ).astype("Int8")
        )

        return result

    @staticmethod
    def target_features(
        frame: pd.DataFrame,
    ) -> pd.DataFrame:

        result = frame.copy()

        target = pd.to_datetime(
            result["Target_Date"]
        )

        result["target_product_age"] = (
            month_difference(
                target,
                result["_launch"],
            )
        )

        result["target_months_to_eol"] = (
            month_difference(
                result["_eol"],
                target,
            )
        )

        result["target_prelaunch"] = (
            result["target_product_age"]
            .lt(0)
            .astype("Int8")
        )

        result["target_post_eol"] = (
            result["target_months_to_eol"]
            .lt(0)
            .astype("Int8")
        )

        return result.drop(
            columns=["_launch", "_eol"],
            errors="ignore",
        )
