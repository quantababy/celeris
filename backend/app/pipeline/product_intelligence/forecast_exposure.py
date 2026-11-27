
import pandas as pd

from app.pipeline.forecasting.contracts import (
    prepare_forecast_keys,
)

from app.pipeline.product_intelligence.contracts import (
    require_columns,
    prepare_identifiers,
    numeric_column,
    nullable_sum,
    complete_sum,
    month_start,
)


class LifecycleForecastExposure:

    def __init__(
        self,
        maximum_forecast_rows=100000,
        near_term_months=3,
        require_verified_lifecycle=True,
        preserve_unknown_forecasts=True,
        flag_post_eol_demand=True,
    ):

        if not 1 <= near_term_months <= 19:

            raise ValueError(
                "Invalid near-term forecast window"
            )

        if not preserve_unknown_forecasts:

            raise ValueError(
                "Missing forecasts must remain unknown"
            )

        if not require_verified_lifecycle:

            raise ValueError(
                "Verified lifecycle boundaries required"
            )

        self.maximum_rows = maximum_forecast_rows

        self.near_term = near_term_months

        self.flag_post_eol = flag_post_eol_demand

    @staticmethod
    def subset_total(
        frame,
        mask,
        field="Point_Forecast",
    ):

        subset = frame.loc[mask, field]

        if subset.empty:

            return 0.0

        return complete_sum(subset)

    def prepare(
        self,
        forecasts,
        lifecycle,
    ):

        if len(forecasts) > self.maximum_rows:

            raise ValueError(
                "Lifecycle forecast row limit exceeded"
            )

        frame = prepare_forecast_keys(
            forecasts
        )

        require_columns(
            frame,
            {"Point_Forecast"},
        )

        if frame.empty:

            raise ValueError(
                "Forecast exposure input is empty"
            )

        if frame["Origin"].nunique() != 1:

            raise ValueError(
                "Expected one forecast origin"
            )

        frame["Point_Forecast"] = numeric_column(

            frame,

            "Point_Forecast",
        )

        required = {

            "SKU_ID",

            "lifecycle_stage",

            "master_metadata_verified",

            "launch_date",

            "eol_date",
        }

        require_columns(
            lifecycle,
            required,
        )

        reference = prepare_identifiers(

            lifecycle[list(required)].copy(),

            ["SKU_ID"],
        )

        if reference["SKU_ID"].duplicated().any():

            raise ValueError(
                "Duplicate lifecycle reference"
            )

        for column in [

            "launch_date",

            "eol_date",
        ]:

            reference[column] = pd.to_datetime(

                reference[column],

                errors="raise",

                format="ISO8601",
            )

        frame = frame.merge(

            reference,

            on="SKU_ID",

            how="left",

            validate="many_to_one",
        )

        frame["master_metadata_verified"] = (

            frame["master_metadata_verified"]

            .map(
                lambda value:
                    str(value).strip().casefold()
                    in {"true", "1"}
            )
        )

        invalid_boundary = (

            frame["launch_date"].notna()

            & frame["eol_date"].notna()

            & frame["eol_date"].lt(
                frame["launch_date"]
            )
        )

        if invalid_boundary.any():

            raise ValueError(
                "Invalid lifecycle date boundaries"
            )

        return frame

    def evaluate(
        self,
        frame,
    ):

        count = len(frame)

        available = int(

            frame["Point_Forecast"]

            .notna()

            .sum()
        )

        verified = bool(

            frame["master_metadata_verified"]

            .all()
        )

        first = frame.iloc[0]

        launch = first["launch_date"]

        eol = first["eol_date"]

        target = frame["Target_Date"]

        near = frame["Horizon"].le(
            self.near_term
        )

        total = complete_sum(
            frame["Point_Forecast"]
        )

        before_launch = None

        after_eol = None

        through_eol = None

        post_eol_rows = None

        post_eol_positive_rows = None

        post_eol_known_units = None

        if verified and pd.notna(launch):

            before_launch = self.subset_total(

                frame,

                target.lt(launch),
            )

        if verified and pd.notna(eol):

            post_mask = target.gt(eol)

            after_eol = self.subset_total(

                frame,

                post_mask,
            )

            through_eol = self.subset_total(

                frame,

                target.le(eol),
            )

            post_eol_rows = int(
                post_mask.sum()
            )

            post_eol_positive_rows = int(

                (

                    post_mask

                    & frame["Point_Forecast"]
                        .gt(0)
                        .fillna(False)

                ).sum()
            )

            post_eol_known_units = (

                nullable_sum(

                    frame.loc[
                        post_mask,
                        "Point_Forecast",
                    ]
                )

                if post_eol_rows

                else 0.0
            )

        signals = []

        if available < count:

            signals.append(
                "incomplete_forecast"
            )

        if not verified:

            signals.append(
                "unverified_lifecycle"
            )

        if (
            before_launch is not None
            and before_launch > 0
        ):

            signals.append(
                "positive_prelaunch_forecast"
            )

        if (

            self.flag_post_eol

            and post_eol_positive_rows is not None

            and post_eol_positive_rows > 0
        ):

            signals.append(
                "positive_post_eol_forecast"
            )

        return {

            "origin":
                str(first["Origin"].date()),

            "lifecycle_stage": (

                first["lifecycle_stage"]

                if pd.notna(
                    first["lifecycle_stage"]
                )

                else "unknown"
            ),

            "master_metadata_verified":
                verified,

            "forecast_rows":
                count,

            "available_forecast_rows":
                available,

            "forecast_coverage":
                available / count,

            "known_forecast_units":

                nullable_sum(
                    frame["Point_Forecast"]
                ),

            "complete_forecast_units":
                total,

            "near_term_forecast_units":
                self.subset_total(
                    frame,
                    near,
                ) if near.any() else None,

            "near_term_forecast_rows":
                int(near.sum()),

            "prelaunch_forecast_units":
                before_launch,

            "through_eol_forecast_units":
                through_eol,

            "post_eol_forecast_units":
                after_eol,

            "post_eol_known_units":
                post_eol_known_units,

            "post_eol_forecast_rows":
                post_eol_rows,

            "post_eol_positive_rows":
                post_eol_positive_rows,

            "post_eol_share_pct": (

                100.0 * after_eol / total

                if after_eol is not None

                and total is not None

                and total > 0

                else None
            ),

            "review_signals":
                "|".join(signals),

            "review_required":
                bool(signals),

            "automatic_forecast_change":
                False,

            "production_ready":
                False,
        }

    def run(
        self,
        forecasts,
        lifecycle,
        expected_origin=None,
    ):

        frame = self.prepare(

            forecasts,

            lifecycle,
        )

        if expected_origin is not None:

            origin = month_start(
                expected_origin
            )

            if not frame["Origin"].eq(origin).all():

                raise ValueError(
                    "Forecast and lifecycle origins differ"
                )

        records = []

        for key, group in frame.groupby(

            ["SKU_ID", "Region"],

            sort=True,
        ):

            records.append({

                "SKU_ID": key[0],

                "Region": key[1],

                **self.evaluate(group),
            })

        result = pd.DataFrame(records)

        post_eol = pd.to_numeric(

            result["post_eol_forecast_units"],

            errors="raise",
        )

        verified = result[
            "master_metadata_verified"
        ]

        summary = {

            "represented_series":
                len(result),

            "verified_lifecycle_series":
                int(verified.sum()),

            "known_forecast_units":
                nullable_sum(
                    result["known_forecast_units"]
                ),

            "complete_forecast_units":
                complete_sum(
                    result["complete_forecast_units"]
                ),

            "known_post_eol_units":
                nullable_sum(

                    pd.to_numeric(
                        result["post_eol_known_units"],
                        errors="raise",
                    )
                ),

            "complete_post_eol_units":
                complete_sum(post_eol),

            "post_eol_evaluable_series":
                int(post_eol.notna().sum()),

            "positive_post_eol_series":

                int(
                    result["post_eol_positive_rows"]
                    .gt(0)
                    .fillna(False)
                    .sum()
                ),

            "review_series":

                int(
                    result["review_required"].sum()
                ),

            "forecast_coverage":

                float(

                    result[
                        "available_forecast_rows"
                    ].sum()

                    / result[
                        "forecast_rows"
                    ].sum()
                ),

            "production_ready": False,

            "automatic_actions": False,
        }

        return {

            "summary": summary,

            "items": result,
        }
