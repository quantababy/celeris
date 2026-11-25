
import numpy as np
import pandas as pd

from app.pipeline.cleaning.ledger import IssueLedger


BUSINESS_KEYS = [
    "Date",
    "SKU_ID",
    "Region",
]


class SalesAggregator:

    def __init__(
        self,
        allow_customer_splits: bool = False,
    ):
        self.allow_customer_splits = (
            allow_customer_splits
        )

    @staticmethod
    def valid_identifier(value) -> bool:

        if pd.isna(value):
            return False

        return str(value).strip().casefold() not in {
            "", "null", "none", "nan", "na", "n/a"
        }

    def prepare(
        self,
        dataframe: pd.DataFrame,
        ledger: IssueLedger,
        filename: str = "train.csv",
    ) -> tuple[pd.DataFrame, pd.DataFrame]:

        if not dataframe.index.is_unique:
            raise ValueError(
                "Source row index must be unique"
            )

        result = dataframe.copy(deep=True)

        reasons = {
            idx: []
            for idx in result.index
        }

        for idx, row in result.iterrows():

            if row.get("_date_status") != "valid":

                reasons[idx].append(
                    "invalid_date"
                )

            if not all(
                self.valid_identifier(row[key])
                for key in ("SKU_ID", "Region")
            ):

                reasons[idx].append(
                    "invalid_business_key"
                )

            if (
                row.get("_record_duplicate_status")
                == "unresolved"
            ):

                reasons[idx].append(
                    "unresolved_record_duplicate"
                )

            if (
                row.get("_Units_Sold_status")
                != "valid"
            ):

                reasons[idx].append(
                    "invalid_units"
                )

            if row.get("_lifecycle_status") != "active":

                reasons[idx].append(
                    "unresolved_lifecycle"
                )

        candidates = result[
            result["_date_status"].eq("valid")
        ]

        for _, group in candidates.groupby(
            BUSINESS_KEYS,
            sort=False,
            dropna=False,
        ):

            if len(group) <= 1:
                continue

            allowed = False

            if (
                self.allow_customer_splits
                and "Record_ID" in group
                and "Customer_Name" in group
            ):

                ids = group["Record_ID"]

                customers = group["Customer_Name"]

                allowed = (
                    ids.map(
                        self.valid_identifier
                    ).all()
                    and ids.is_unique
                    and customers.map(
                        self.valid_identifier
                    ).all()
                    and customers.is_unique
                )

            if not allowed:

                for idx in group.index:

                    reasons[idx].append(
                        "unresolved_business_key"
                    )

            # Prevent partial aggregation of a month
            # containing unresolved transactions.
            if any(
                reasons[idx]
                for idx in group.index
            ):

                for idx in group.index:

                    if not reasons[idx]:

                        reasons[idx].append(
                            "incomplete_monthly_group"
                        )

        for idx, issues in reasons.items():

            for issue in issues:

                ledger.log(
                    rule_id="GATE",
                    filename=filename,
                    row_reference=idx,
                    issue_type=issue,
                    action="review",
                    reason=(
                        "Excluded from eligible "
                        "monthly demand aggregation"
                    ),
                    confidence=1.0,
                )

        result["_exclusion_reason"] = [
            "|".join(reasons[idx])
            for idx in result.index
        ]

        eligible = result[
            result["_exclusion_reason"].eq("")
        ].copy()

        unresolved = result[
            result["_exclusion_reason"].ne("")
        ].copy()

        return eligible, unresolved

    def aggregate(
        self,
        eligible: pd.DataFrame,
        ledger: IssueLedger,
        filename: str = "train.csv",
    ) -> pd.DataFrame:

        columns = BUSINESS_KEYS + [
            "Units_Observed",
            "Revenue_USD",
            "Price_USD",
            "transaction_count",
            "financial_status",
        ]

        rows = []

        for key, group in eligible.groupby(
            BUSINESS_KEYS,
            sort=True,
            dropna=False,
        ):

            date, sku, region = key

            units = float(
                group["Units_Observed"].sum(
                    min_count=1
                )
            )

            if not np.isfinite(units) or units < 0:

                raise ValueError(
                    f"Invalid aggregated units: {key}"
                )

            financially_valid = (
                group["_revenue_status"]
                .eq("reconciled")
                .all()
                and group["_price_status"]
                .isin([
                    "reference_matched",
                    "scale_corrected",
                ])
                .all()
                and group["Revenue_USD"].notna().all()
            )

            revenue = (
                float(group["Revenue_USD"].sum())
                if financially_valid
                else None
            )

            price = (
                revenue / units
                if revenue is not None and units > 0
                else None
            )

            rows.append({
                "Date": pd.Timestamp(date),
                "SKU_ID": sku,
                "Region": region,
                "Units_Observed": units,
                "Revenue_USD": revenue,
                "Price_USD": price,
                "transaction_count": len(group),
                "financial_status": (
                    "reconciled"
                    if financially_valid
                    else "review"
                ),
            })

            if len(group) > 1:

                ledger.log(
                    rule_id="R04",
                    filename=filename,
                    row_reference="|".join(
                        map(str, key)
                    ),
                    before=list(group.index),
                    after={
                        "units": units,
                        "transaction_count": len(group),
                    },
                    issue_type="customer_split_aggregation",
                    action="aggregated",
                    reason=(
                        "Aggregate reviewed transactions "
                        "to monthly SKU-region grain"
                    ),
                    confidence=1.0,
                )

        result = pd.DataFrame(
            rows,
            columns=columns,
        )

        result["Date"] = pd.to_datetime(
            result["Date"]
        )

        for column in (
            "Units_Observed",
            "Revenue_USD",
            "Price_USD",
        ):

            result[column] = pd.array(
                result[column],
                dtype="Float64",
            )

        if result.duplicated(
            BUSINESS_KEYS
        ).any():

            raise AssertionError(
                "Monthly output contains duplicate keys"
            )

        return result
