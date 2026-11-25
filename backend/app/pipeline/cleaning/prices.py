
import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.pipeline.cleaning.ledger import IssueLedger


@dataclass(frozen=True)
class PriceReference:

    sku: str
    year: int
    price: float
    observations: int
    support: float


class PriceReconciler:

    def __init__(
        self,
        minimum_observations: int = 5,
        minimum_support: float = 0.80,
        relative_tolerance: float = 0.005,
        absolute_tolerance: float = 0.01,
        scale_factors: tuple = (
            0.001, 0.01, 0.1, 10, 100, 1000
        ),
        auto_repair: bool = False,
    ):

        self.minimum_observations = minimum_observations
        self.minimum_support = minimum_support
        self.rtol = relative_tolerance
        self.atol = absolute_tolerance
        self.scale_factors = scale_factors
        self.auto_repair = auto_repair

    def close(self, a: float, b: float) -> bool:

        return math.isclose(
            a,
            b,
            rel_tol=self.rtol,
            abs_tol=self.atol,
        )

    @staticmethod
    def number(value) -> float | None:

        try:
            value = float(value)

        except (ValueError, TypeError, OverflowError):
            return None

        return value if math.isfinite(value) else None

    def build_reference(
        self,
        dataframe: pd.DataFrame,
        sku_column: str = "SKU_ID",
        date_column: str = "_parsed_date",
        units_column: str = "Units_Sold_numeric",
        price_column: str = "Unit_Price_numeric",
        revenue_column: str = "Revenue_numeric",
        event_column: str | None = None,
    ) -> dict[tuple[str, int], PriceReference]:

        required = [
            sku_column,
            date_column,
            units_column,
            price_column,
            revenue_column,
        ]

        missing = set(required) - set(dataframe.columns)

        if missing:
            raise KeyError(sorted(missing))

        df = dataframe[required].copy()

        df["_year"] = pd.to_datetime(
            df[date_column],
            errors="coerce",
        ).dt.year

        for col in (
            units_column,
            price_column,
            revenue_column,
        ):
            df[col] = pd.to_numeric(
                df[col],
                errors="coerce",
            ).astype(float)

        valid = (
            df[sku_column].notna()
            & df["_year"].notna()
            & np.isfinite(df[units_column])
            & np.isfinite(df[price_column])
            & np.isfinite(df[revenue_column])
            & (df[units_column] > 0)
            & (df[price_column] > 0)
            & (df[revenue_column] > 0)
        )

        valid &= np.isclose(
            df[units_column] * df[price_column],
            df[revenue_column],
            rtol=self.rtol,
            atol=self.atol,
        )

        if event_column and event_column in dataframe:
            valid &= ~dataframe[event_column].eq(True)

        if "_record_duplicate_status" in dataframe:
            valid &= dataframe[
                "_record_duplicate_status"
            ].ne("unresolved")

        df = df.loc[valid].copy()

        df["_price_bucket"] = df[
            price_column
        ].round(2)

        references = {}

        for (sku, year), group in df.groupby(
            [sku_column, "_year"],
            sort=False,
        ):

            total = len(group)

            if total < self.minimum_observations:
                continue

            counts = group[
                "_price_bucket"
            ].value_counts()

            winning_price = float(counts.index[0])

            support = float(
                counts.iloc[0] / total
            )

            if support < self.minimum_support:
                continue

            if winning_price <= 0:
                continue

            references[(str(sku), int(year))] = (
                PriceReference(
                    sku=str(sku),
                    year=int(year),
                    price=winning_price,
                    observations=total,
                    support=support,
                )
            )

        return references

    def detect_factor(
        self,
        ratio: float,
    ) -> float | None:

        for factor in self.scale_factors:

            if self.close(ratio, factor):
                return float(factor)

        return None

    def reconcile(
        self,
        dataframe: pd.DataFrame,
        references: dict,
        ledger: IssueLedger,
        filename: str,
        units_column: str = "Units_Sold_numeric",
        price_column: str = "Unit_Price_numeric",
        revenue_column: str = "Revenue_numeric",
        sku_column: str = "SKU_ID",
        date_column: str = "_parsed_date",
        event_column: str | None = None,
    ) -> pd.DataFrame:

        if not dataframe.index.is_unique:
            raise ValueError(
                "Unique row indices are required"
            )

        result = dataframe.copy(deep=True)

        result["Units_Observed"] = pd.to_numeric(
            result[units_column],
            errors="coerce",
        ).astype("Float64")

        result["Price_USD"] = pd.to_numeric(
            result[price_column],
            errors="coerce",
        ).astype("Float64")

        result["Revenue_USD"] = pd.to_numeric(
            result[revenue_column],
            errors="coerce",
        ).astype("Float64")

        result["_reference_price"] = pd.Series(
            pd.NA,
            index=result.index,
            dtype="Float64",
        )

        result["_price_status"] = "unprocessed"

        result["_revenue_status"] = "unprocessed"

        for idx, row in result.iterrows():

            units = self.number(
                row["Units_Observed"]
            )

            price = self.number(
                row["Price_USD"]
            )

            revenue = self.number(
                row["Revenue_USD"]
            )

            date = pd.to_datetime(
                row[date_column],
                errors="coerce",
            )

            if (
                units is None
                or price is None
                or revenue is None
                or pd.isna(date)
                or units < 0
                or price <= 0
                or revenue < 0
            ):

                result.at[
                    idx, "_price_status"
                ] = "invalid_input"

                result.at[
                    idx, "_revenue_status"
                ] = "review"

                ledger.log(
                    rule_id="R07",
                    filename=filename,
                    row_reference=idx,
                    issue_type="invalid_reconciliation_input",
                    action="review",
                    reason="Missing or invalid financial input",
                    confidence=0.0,
                )

                continue

            reference = references.get(
                (str(row[sku_column]), date.year)
            )

            arithmetic_ok = self.close(
                units * price,
                revenue,
            )

            result.at[
                idx, "_revenue_status"
            ] = (
                "reconciled"
                if arithmetic_ok
                else "mismatch"
            )

            if (
                event_column
                and event_column in row.index
                and pd.notna(row[event_column])
                and row[event_column] == True
            ):

                result.at[
                    idx, "_price_status"
                ] = "event_review"

                ledger.log(
                    rule_id="R06",
                    filename=filename,
                    row_reference=idx,
                    before=price,
                    after=price,
                    issue_type="price_event",
                    action="retained",
                    reason="Possible legitimate price event",
                    confidence=0.5,
                )

                continue

            if reference is None:

                result.at[
                    idx, "_price_status"
                ] = "reference_unavailable"

                if not arithmetic_ok:

                    ledger.log(
                        rule_id="R07",
                        filename=filename,
                        row_reference=idx,
                        issue_type="revenue_mismatch",
                        action="review",
                        reason="No reliable reference price",
                        confidence=0.0,
                    )

                continue

            expected = reference.price

            result.at[
                idx, "_reference_price"
            ] = expected

            if self.close(price, expected):

                result.at[
                    idx, "_price_status"
                ] = "reference_matched"

            else:

                factor = self.detect_factor(
                    price / expected
                )

                if factor is None:

                    result.at[
                        idx, "_price_status"
                    ] = "price_deviation"

                    ledger.log(
                        rule_id="R06",
                        filename=filename,
                        row_reference=idx,
                        column=price_column,
                        before=price,
                        after=price,
                        issue_type="unexplained_price_deviation",
                        action="review",
                        reason="Price differs from reference",
                        confidence=0.5,
                    )

                else:

                    result.at[
                        idx, "_price_status"
                    ] = "suspected_scale_error"

                    # Safe repair candidate:
                    # observed revenue independently
                    # agrees with the reference price.
                    independently_supported = (
                        units > 0
                        and self.close(
                            units * expected,
                            revenue,
                        )
                    )

                    if (
                        self.auto_repair
                        and independently_supported
                        and not arithmetic_ok
                    ):

                        result.at[
                            idx, "Price_USD"
                        ] = expected

                        result.at[
                            idx, "_price_status"
                        ] = "scale_corrected"

                        result.at[
                            idx, "_revenue_status"
                        ] = "reconciled"

                        ledger.log(
                            rule_id="R06",
                            filename=filename,
                            row_reference=idx,
                            column=price_column,
                            before=price,
                            after=expected,
                            issue_type="price_scale_error",
                            action="corrected",
                            reason=(
                                f"Scale factor {factor}; "
                                "revenue supports reference"
                            ),
                            confidence=0.95,
                        )

                        continue

                    ledger.log(
                        rule_id="R06",
                        filename=filename,
                        row_reference=idx,
                        column=price_column,
                        before=price,
                        after=price,
                        issue_type="suspected_scale_error",
                        action="review",
                        reason=f"Candidate scale factor {factor}",
                        confidence=0.8,
                    )

            if not arithmetic_ok:

                ledger.log(
                    rule_id="R07",
                    filename=filename,
                    row_reference=idx,
                    column=revenue_column,
                    before=revenue,
                    after=revenue,
                    issue_type="revenue_mismatch",
                    action="review",
                    reason=(
                        f"Units x price = {units * price}; "
                        "field responsibility unresolved"
                    ),
                    confidence=0.5,
                )

        return result
