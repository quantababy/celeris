
import numpy as np
import pandas as pd


METADATA = {
    "Origin",
    "SKU_ID",
    "Region",
    "Target_Date",
    "Target",
    "Target_Available_Date",
    "history_cutoff",
    "dataset_role",
    "Predecessor_SKU",
}


FORBIDDEN = {
    "Demand_Unconstrained",
    "Units_Observed",
    "history_demand",
    "requested_demand",
    "final_anomaly",
    "cycle_support",
    "resolution_reason",
}


ALLOWED_PREFIXES = (
    "origin_",
    "lag_",
    "rolling_",
    "intermittency_",
    "lifecycle_",
    "hierarchy_",
    "coldstart_",
    "predecessor_",
    "target_",
    "macro_",
)


ALLOWED_CATEGORIES = {
    "demand_class",
    "Product_Family",
}


class LeakageValidator:

    def __init__(self, horizon=19):

        self.horizon = horizon

    def validate(
        self,
        frame: pd.DataFrame,
        training_as_of=None,
    ) -> dict:

        required = {
            "Origin",
            "Target_Date",
            "Horizon",
            "SKU_ID",
            "Region",
            "history_cutoff",
        }

        missing = required - set(
            frame.columns
        )

        if missing:
            raise KeyError(sorted(missing))

        if frame.empty:
            raise ValueError(
                "Feature dataset is empty"
            )

        if not frame.columns.is_unique:
            raise ValueError(
                "Duplicate feature columns"
            )

        forbidden = FORBIDDEN & set(
            frame.columns
        )

        if forbidden:

            raise ValueError(
                f"Forbidden features: {sorted(forbidden)}"
            )

        keys = [
            "Origin",
            "SKU_ID",
            "Region",
            "Horizon",
        ]

        if frame[keys].isna().any().any():
            raise ValueError(
                "Missing direct forecast keys"
            )

        if frame.duplicated(keys).any():
            raise ValueError(
                "Duplicate direct forecast keys"
            )

        origin = pd.to_datetime(
            frame["Origin"]
        )

        target = pd.to_datetime(
            frame["Target_Date"]
        )

        history_cutoff = pd.to_datetime(
            frame["history_cutoff"]
        )

        if (
            origin.isna().any()
            or target.isna().any()
            or history_cutoff.isna().any()
        ):

            raise ValueError(
                "Missing temporal metadata"
            )

        if history_cutoff.gt(origin).any():

            raise ValueError(
                "Historical feature cutoff exceeds origin"
            )

        if target.le(origin).any():

            raise ValueError(
                "Target must occur after origin"
            )

        actual_horizon = (
            (target.dt.year - origin.dt.year) * 12
            + target.dt.month
            - origin.dt.month
        )

        if not actual_horizon.eq(
            frame["Horizon"]
        ).all():

            raise ValueError(
                "Incorrect forecast horizon alignment"
            )

        if not frame["Horizon"].between(
            1, self.horizon
        ).all():

            raise ValueError(
                "Forecast horizon outside bounds"
            )

        if training_as_of is not None:

            cutoff = (
                pd.Timestamp(training_as_of)
                .to_period("M")
                .to_timestamp()
            )

            if "Target" not in frame:

                raise ValueError(
                    "Training labels unavailable"
                )

            available = pd.to_datetime(
                frame["Target_Available_Date"]
            )

            if (
                available.isna().any()
                or available.gt(cutoff).any()
                or available.lt(target).any()
            ):

                raise ValueError(
                    "Training target unavailable at cutoff"
                )

            if target.gt(cutoff).any():

                raise ValueError(
                    "Future training labels detected"
                )

            values = pd.to_numeric(
                frame["Target"],
                errors="coerce",
            ).to_numpy(
                dtype=float,
                na_value=np.nan,
            )

            if (
                not np.isfinite(values).all()
                or (values < 0).any()
            ):

                raise ValueError(
                    "Invalid or unavailable training targets"
                )

        elif "Target" in frame:

            raise ValueError(
                "Inference dataset contains training labels"
            )

        features = self.feature_columns(
            frame
        )

        return {
            "status": "passed",
            "rows": len(frame),
            "feature_count": len(features),
            "maximum_origin": str(
                origin.max().date()
            ),
            "maximum_target": str(
                target.max().date()
            ),
        }

    @staticmethod
    def feature_columns(
        frame: pd.DataFrame,
    ) -> list[str]:

        columns = [
            column
            for column in frame.columns
            if column not in METADATA
        ]

        unsupported = [
            column
            for column in columns
            if not (
                column == "Horizon"
                or column in ALLOWED_CATEGORIES
                or column.startswith(
                    ALLOWED_PREFIXES
                )
            )
        ]

        if unsupported:

            raise ValueError(
                "Unregistered feature columns: "
                + str(unsupported)
            )

        return columns

    def model_matrix(
        self,
        frame: pd.DataFrame,
    ) -> pd.DataFrame:

        return frame[
            self.feature_columns(frame)
        ].copy()
