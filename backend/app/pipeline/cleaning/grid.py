
from dataclasses import dataclass

import numpy as np
import pandas as pd

from app.pipeline.cleaning.ledger import IssueLedger


@dataclass(frozen=True)
class CycleEstimate:

    cycle: int | None
    support: float
    observations: int
    anchor_month: int | None


class DemandGridBuilder:

    def __init__(
        self,
        supported_cycles: tuple = (1, 2, 3, 6),
        minimum_orders: int = 6,
        minimum_cycle_support: float = 0.90,
        minimum_history_months: int = 12,
        max_grid_rows: int = 2000000,
    ):

        self.supported_cycles = supported_cycles
        self.minimum_orders = minimum_orders
        self.minimum_cycle_support = (
            minimum_cycle_support
        )
        self.minimum_history_months = (
            minimum_history_months
        )
        self.max_grid_rows = max_grid_rows

    @staticmethod
    def month_number(date) -> int:

        date = pd.Timestamp(date)

        return date.year * 12 + date.month

    def estimate_cycle(
        self,
        dates,
    ) -> CycleEstimate:

        months = sorted({
            self.month_number(date)
            for date in dates
            if pd.notna(date)
        })

        n = len(months)

        if n < self.minimum_orders:

            return CycleEstimate(
                None, 0.0, n, None
            )

        if (
            months[-1] - months[0] + 1
            < self.minimum_history_months
        ):

            return CycleEstimate(
                None, 0.0, n, None
            )

        gaps = np.diff(months)

        candidates = [
            (
                cycle,
                float(np.mean(gaps == cycle)),
            )
            for cycle in self.supported_cycles
        ]

        cycle, support = max(
            candidates,
            key=lambda item: item[1],
        )

        if support < self.minimum_cycle_support:

            return CycleEstimate(
                None, support, n, None
            )

        # Require all observed positive orders
        # to align with the estimated cycle phase.
        phases = {
            month % cycle
            for month in months
        }

        if len(phases) != 1:

            return CycleEstimate(
                None, support, n, None
            )

        return CycleEstimate(
            cycle=cycle,
            support=support,
            observations=n,
            anchor_month=months[-1],
        )

    def build(
        self,
        sales: pd.DataFrame,
        valid_pairs: pd.DataFrame,
        master: dict,
        ledger: IssueLedger,
        history_start: str = "2019-01-01",
        history_end: str = "2026-10-01",
    ) -> pd.DataFrame:

        keys = ["Date", "SKU_ID", "Region"]

        required = set(keys + ["Units_Observed"])

        if missing := required - set(sales.columns):
            raise KeyError(sorted(missing))

        df = sales.copy(deep=True)

        df["Date"] = pd.to_datetime(
            df["Date"],
            errors="raise",
        ).dt.to_period("M").dt.to_timestamp()

        if df[keys].isna().any().any():
            raise ValueError("Missing business keys")

        if df.duplicated(keys).any():

            raise ValueError(
                "Resolve duplicate business keys "
                "before constructing the demand grid"
            )

        pairs = valid_pairs[
            ["SKU_ID", "Region"]
        ].drop_duplicates()

        if pairs.isna().any().any():
            raise ValueError("Missing SKU-region keys")

        months = pd.date_range(
            history_start,
            history_end,
            freq="MS",
        )

        if len(months) * len(pairs) > self.max_grid_rows:

            raise ValueError(
                "Requested grid exceeds row limit"
            )

        pair_set = set(
            pairs.itertuples(
                index=False, name=None
            )
        )

        sales_pairs = set(
            df[["SKU_ID", "Region"]]
            .itertuples(index=False, name=None)
        )

        if not sales_pairs.issubset(pair_set):
            raise ValueError(
                "valid_pairs excludes observed sales"
            )

        df = df[df["Date"].isin(months)]

        grouped = {
            key: group.set_index("Date")
            for key, group in df.groupby(
                ["SKU_ID", "Region"],
                sort=False,
            )
        }

        rows = []

        for sku, region in pairs.itertuples(
            index=False,
            name=None,
        ):

            group = grouped.get((sku, region))

            lifecycle = master.get(str(sku), {})

            master_valid = lifecycle.get(
                "valid", False
            )

            launch = lifecycle.get("launch")
            eol = lifecycle.get("eol")

            first_observed = (
                group.index.min()
                if group is not None
                else None
            )

            if group is not None:

                units = pd.to_numeric(
                    group["Units_Observed"],
                    errors="coerce",
                )

                positive = units.gt(0).fillna(False)

                cycle = self.estimate_cycle(
                    group.index[positive]
                )

            else:

                cycle = CycleEstimate(
                    None, 0.0, 0, None
                )

            for date in months:

                # Observations are preserved, even
                # when lifecycle metadata conflicts.
                if (
                    group is not None
                    and date in group.index
                ):

                    value = group.at[
                        date, "Units_Observed"
                    ]

                    status = (
                        "unknown"
                        if pd.isna(value)
                        else "observed"
                    )

                elif (
                    master_valid
                    and (
                        (
                            launch is not None
                            and date < launch
                        )
                        or (
                            eol is not None
                            and date > eol
                        )
                    )
                ):

                    status = "structural"
                    value = pd.NA

                elif (
                    master_valid
                    and first_observed is not None
                    and date >= first_observed
                    and cycle.cycle is not None
                    and cycle.cycle > 1
                    and (
                        self.month_number(date)
                        - cycle.anchor_month
                    ) % cycle.cycle != 0
                ):

                    status = "true_zero"
                    value = 0.0

                    ledger.log(
                        rule_id="R09",
                        filename="grid_full.parquet",
                        row_reference=(
                            f"{sku}|{region}|{date.date()}"
                        ),
                        column="Units_Observed",
                        before=None,
                        after=0.0,
                        issue_type="off_cycle_zero",
                        action="corrected",
                        reason=(
                            f"Stable {cycle.cycle}-month "
                            "ordering cycle"
                        ),
                        confidence=cycle.support,
                    )

                else:

                    status = "unknown"
                    value = pd.NA

                rows.append({
                    "Date": date,
                    "SKU_ID": sku,
                    "Region": region,
                    "Units_Observed": value,
                    "row_status": status,
                    "ordering_cycle": cycle.cycle,
                    "cycle_support": cycle.support,
                })

        result = pd.DataFrame(
            rows,
            columns=[
                "Date",
                "SKU_ID",
                "Region",
                "Units_Observed",
                "row_status",
                "ordering_cycle",
                "cycle_support",
            ],
        )

        result["Units_Observed"] = pd.array(
            result["Units_Observed"],
            dtype="Float64",
        )

        result["ordering_cycle"] = pd.array(
            result["ordering_cycle"],
            dtype="Int64",
        )

        return result
