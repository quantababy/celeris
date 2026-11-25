
import numpy as np
import pandas as pd


LEVELS = {
    "sku": ["SKU_ID"],
    "region": ["Region"],
    "family": ["Product_Family"],
    "family_region": [
        "Product_Family", "Region"
    ],
    "portfolio": [],
}


class HierarchyFeatures:

    def __init__(
        self,
        levels=(
            "sku",
            "region",
            "family",
            "family_region",
            "portfolio",
        ),
        minimum_peer_series=2,
        minimum_peer_coverage=0.75,
    ):

        if not set(levels).issubset(LEVELS):
            raise ValueError(
                "Unsupported hierarchy level"
            )

        if minimum_peer_series < 1:
            raise ValueError(
                "Minimum peers must be positive"
            )

        if not 0 < minimum_peer_coverage <= 1:
            raise ValueError(
                "Invalid peer coverage threshold"
            )

        self.levels = tuple(levels)

        self.minimum_peers = minimum_peer_series

        self.minimum_coverage = (
            minimum_peer_coverage
        )

    def transform(
        self,
        snapshots: pd.DataFrame,
    ) -> pd.DataFrame:

        result = snapshots.copy()

        keys = [
            "Origin",
            "SKU_ID",
            "Region",
        ]

        if result.duplicated(keys).any():
            raise ValueError(
                "Duplicate hierarchy snapshot keys"
            )

        if "Product_Family" not in result:
            result["Product_Family"] = pd.NA

        demand = pd.to_numeric(
            result["lag_1"],
            errors="coerce",
        ).astype(float)

        demand = demand.where(
            np.isfinite(demand)
            & demand.ge(0)
        )

        result["_hierarchy_demand"] = demand

        for level in self.levels:

            dimensions = LEVELS[level]

            grouping = [
                "Origin",
                *dimensions,
            ]

            grouped = result.groupby(
                grouping,
                sort=False,
                dropna=True,
            )["_hierarchy_demand"]

            total = grouped.transform("sum")
            valid = grouped.transform("count")
            size = grouped.transform("size")

            own_available = (
                demand.notna().astype(int)
            )

            peer_total = (
                total - demand.fillna(0)
            )

            peer_valid = (
                valid - own_available
            )

            peer_size = size - 1

            coverage = (
                peer_valid
                / peer_size.where(peer_size > 0)
            )

            eligible = (
                peer_valid.ge(
                    self.minimum_peers
                )

                & coverage.ge(
                    self.minimum_coverage
                )
            )

            prefix = f"hierarchy_{level}"

            result[f"{prefix}_peer_count"] = (
                peer_valid
            )

            result[f"{prefix}_coverage"] = (
                coverage
            )

            result[f"{prefix}_peer_sum"] = (
                peer_total.where(eligible)
            )

            result[f"{prefix}_peer_mean"] = (
                peer_total
                / peer_valid.where(peer_valid > 0)
            ).where(eligible)

            result[f"{prefix}_own_share"] = (
                demand / total.where(total > 0)
            ).where(
                eligible & demand.notna()
            )

        return result.drop(
            columns="_hierarchy_demand"
        )
