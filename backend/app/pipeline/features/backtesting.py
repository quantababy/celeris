
import pandas as pd

from app.pipeline.features.contracts import (
    prepare_history,
)


class BacktestDatasetBuilder:

    def __init__(
        self,
        builder,
        history,
        master,
    ):

        self.builder = builder
        self.history = history
        self.master = master

    def evaluation(self, origin):

        origin = pd.Timestamp(
            origin
        ).to_period("M").to_timestamp()

        source = prepare_history(
            self.history,
            **self.builder.availability,
        )

        end = origin + pd.DateOffset(
            months=self.builder.origins.horizon
        )

        known_series = source.loc[
            source["Date"].le(origin),
            ["SKU_ID", "Region"],
        ].drop_duplicates()

        evaluation = source.loc[
            source["Date"].gt(origin)
            & source["Date"].le(end)
            & source["history_demand"].notna(),
            [
                "Date",
                "SKU_ID",
                "Region",
                "history_demand",
            ],
        ].copy()

        # Do not discover future-only series
        # from evaluation-period sales.
        evaluation = evaluation.merge(
            known_series,
            on=["SKU_ID", "Region"],
            how="inner",
            validate="many_to_one",
        )

        if evaluation.empty:

            raise ValueError(
                f"No evaluation labels for {origin}"
            )

        keys = evaluation[
            ["Date", "SKU_ID", "Region"]
        ]

        inference = self.builder.inference(
            self.history,
            self.master,
            keys,
            origin=origin,
        )

        labels = evaluation.rename(
            columns={
                "Date": "Target_Date",
                "history_demand": "Actual",
            }
        )

        labels["Origin"] = origin

        return inference, labels
