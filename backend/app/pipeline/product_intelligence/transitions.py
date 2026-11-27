
import pandas as pd

from app.pipeline.product_intelligence.contracts import (
    SERIES_KEYS,
    month_start,
    prepare_history,
    prepare_identifiers,
    require_columns,
    paired_demand,
)


class ProductTransitionEngine:

    def __init__(
        self,
        comparison_months=6,
        minimum_comparable_months=5,
        reject_self_references=True,
        reject_cyclic_relationships=True,
        allow_causal_migration_claims=False,
    ):

        if not (
            1 <= minimum_comparable_months
            <= comparison_months
        ):
            raise ValueError(
                "Invalid transition comparison coverage"
            )

        if allow_causal_migration_claims:
            raise ValueError(
                "Causal migration claims unsupported"
            )

        self.window = comparison_months
        self.minimum = minimum_comparable_months

        self.reject_self = reject_self_references
        self.reject_cycles = reject_cyclic_relationships

    def relationships(self, master):

        require_columns(
            master,
            {"SKU_ID"},
        )

        frame = prepare_identifiers(
            master.copy(),
            ["SKU_ID"],
        )

        if frame["SKU_ID"].duplicated().any():
            raise ValueError(
                "Duplicate transition master SKU"
            )

        if "Predecessor_SKU" not in frame:

            return {}

        predecessor = (
            frame["Predecessor_SKU"]
            .astype("string")
            .str.strip()
            .replace("", pd.NA)
        )

        links = dict(
            zip(
                frame.loc[
                    predecessor.notna(),
                    "SKU_ID",
                ],
                predecessor.dropna(),
            )
        )

        identifiers = set(frame["SKU_ID"])

        for successor, previous in links.items():

            if successor == previous and self.reject_self:

                raise ValueError(
                    f"Self-referencing predecessor: {successor}"
                )

            if previous not in identifiers:

                raise ValueError(
                    f"Unknown predecessor SKU: {previous}"
                )

        if self.reject_cycles:

            completed = set()

            for sku in links:

                current = sku
                visited = set()

                while current in links:

                    if current in completed:
                        break

                    if current in visited:

                        raise ValueError(
                            "Cyclic predecessor relationship"
                        )

                    visited.add(current)

                    current = links[current]

                completed.update(visited)

        return links

    def run(
        self,
        master,
        history,
        as_of,
        contracts_confirmed=False,
    ):

        links = self.relationships(master)

        history = prepare_history(history)

        origin = month_start(as_of)

        dates = pd.date_range(
            end=origin,
            periods=self.window,
            freq="MS",
        )

        history = history.loc[
            history["Date"].isin(dates)
        ].copy()

        valid = (
            history["demand_method"].isin([
                "observed_proxy",
                "stockout_accounting",
            ])
            & ~history["row_status"].isin([
                "structural",
                "structural_zero",
            ])
        )

        history["eligible_demand"] = (
            history["Demand_Unconstrained"]
            .where(valid)
        )

        lookup = {
            key: group.set_index(
                "Date"
            )["eligible_demand"].reindex(dates)

            for key, group in history.groupby(
                SERIES_KEYS,
                sort=False,
            )
        }

        regions = {}

        for sku, region in lookup:

            regions.setdefault(
                sku,
                set(),
            ).add(region)

        records = []

        for successor, predecessor in links.items():

            represented_regions = (
                regions.get(successor, set())
                | regions.get(predecessor, set())
            )

            for region in sorted(represented_regions):

                empty = pd.Series(
                    pd.NA,
                    index=dates,
                    dtype="Float64",
                )

                old = lookup.get(
                    (predecessor, region),
                    empty,
                )

                new = lookup.get(
                    (successor, region),
                    empty,
                )

                result = paired_demand(
                    old,
                    new,
                    self.minimum,
                )

                old_total = result["left_units"]
                new_total = result["right_units"]

                combined = (
                    old_total + new_total
                    if result["complete"]
                    else None
                )

                share = (
                    new_total / combined * 100.0
                    if combined is not None
                    and combined > 0
                    else None
                )

                records.append({

                    "Predecessor_SKU": predecessor,

                    "Successor_SKU": successor,

                    "Region": region,

                    "as_of": str(origin.date()),

                    "predecessor_demand": old_total,

                    "successor_demand": new_total,

                    "combined_demand": combined,

                    "successor_share_pct": share,

                    "comparable_months":
                        result["comparable_months"],

                    "comparison_coverage":
                        result["comparable_months"]
                        / self.window,

                    "relationship_verified":
                        bool(contracts_confirmed),

                    "transition_status": (

                        "unverified_relationship"

                        if not contracts_confirmed

                        else "insufficient_evidence"

                        if not result["complete"]

                        else "comparable"
                    ),

                    "causal_migration_established": False,
                })

        columns = [
            "Predecessor_SKU",
            "Successor_SKU",
            "Region",
            "as_of",
            "predecessor_demand",
            "successor_demand",
            "combined_demand",
            "successor_share_pct",
            "comparable_months",
            "comparison_coverage",
            "relationship_verified",
            "transition_status",
            "causal_migration_established",
        ]

        return pd.DataFrame(
            records,
            columns=columns,
        )
