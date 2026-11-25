
import pandas as pd


class ColdStartFeatures:

    def __init__(
        self,
        enable_predecessor_features=True,
        minimum_history_months=6,
    ):

        if minimum_history_months < 1:
            raise ValueError(
                "Minimum history must be positive"
            )

        self.enable_predecessor = (
            enable_predecessor_features
        )

        self.minimum_history = (
            minimum_history_months
        )

    def transform(
        self,
        snapshots: pd.DataFrame,
    ) -> pd.DataFrame:

        result = snapshots.copy()

        if "Predecessor_SKU" not in result:
            result["Predecessor_SKU"] = pd.NA

        history = result[
            "rolling_12_count"
        ]

        result["coldstart_insufficient_history"] = (
            history.lt(self.minimum_history)
            .astype("Int8")
        )

        predecessor_columns = [
            "lag_1",
            "lag_12",
            "rolling_6_mean",
            "rolling_12_mean",
            "intermittency_adi",
            "intermittency_cv2",
        ]

        result["Predecessor_SKU"] = (
            result["Predecessor_SKU"]
            .astype("string")
        )

        # Do not use invalid self-references.
        self_reference = (
            result["Predecessor_SKU"]
            .eq(result["SKU_ID"])
            .fillna(False)
        )

        result.loc[
            self_reference,
            "Predecessor_SKU",
        ] = pd.NA

        if not self.enable_predecessor:

            result["Predecessor_SKU"] = pd.NA

        lookup = snapshots[
            [
                "Origin",
                "Region",
                "SKU_ID",
                *predecessor_columns,
            ]
        ].copy()

        lookup["SKU_ID"] = (
            lookup["SKU_ID"].astype("string")
        )

        rename = {
            column: f"predecessor_{column}"
            for column in predecessor_columns
        }

        rename["SKU_ID"] = "Predecessor_SKU"

        lookup = lookup.rename(
            columns=rename
        )

        result = result.merge(
            lookup,
            on=[
                "Origin",
                "Region",
                "Predecessor_SKU",
            ],
            how="left",
            validate="many_to_one",
        )

        result["predecessor_history_available"] = (
            result["predecessor_rolling_6_mean"]
            .notna()
            .astype("int8")
        )

        return result
