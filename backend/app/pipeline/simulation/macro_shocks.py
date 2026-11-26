
import numpy as np
import pandas as pd


REQUIRED_COLUMNS = {
    "Date",
    "Indicator",
    "Value",
    "Available_Date",
    "Kind",
}


class MacroShockEngine:

    def __init__(
        self,
        indicator_bounds=None,
    ):

        self.bounds = (
            indicator_bounds or {}
        )

    def prepare(self, source):

        missing = (
            REQUIRED_COLUMNS
            - set(source.columns)
        )

        if missing:
            raise KeyError(
                sorted(missing)
            )

        frame = source.copy(
            deep=True
        ).reset_index(drop=True)

        frame["Date"] = pd.to_datetime(
            frame["Date"],
            errors="raise",
        )

        frame["Available_Date"] = (
            pd.to_datetime(
                frame["Available_Date"],
                errors="raise",
            )
        )

        if frame[
            ["Date", "Available_Date"]
        ].isna().any().any():

            raise ValueError(
                "Missing macroeconomic dates"
            )

        canonical = (
            frame["Date"]
            .dt.to_period("M")
            .dt.to_timestamp()
        )

        if not frame["Date"].eq(
            canonical
        ).all():

            raise ValueError(
                "Macro dates must be month-start"
            )

        frame["Indicator"] = (
            frame["Indicator"]
            .astype("string")
            .str.strip()
        )

        if (
            frame["Indicator"].isna().any()

            or frame["Indicator"].eq("").any()
        ):

            raise ValueError(
                "Invalid indicator identifiers"
            )

        frame["Kind"] = (
            frame["Kind"]
            .astype("string")
            .str.lower()
        )

        if not frame["Kind"].isin(
            ["actual", "projection"]
        ).all():

            raise ValueError(
                "Invalid macroeconomic observation kind"
            )

        frame["Value"] = pd.to_numeric(
            frame["Value"],
            errors="raise",
        ).astype(float)

        if not np.isfinite(
            frame["Value"]
        ).all():

            raise ValueError(
                "Invalid macroeconomic values"
            )

        if "Scenario" not in frame:

            frame["Scenario"] = "baseline"

        if frame["Scenario"].isna().any():

            raise ValueError(
                "Missing macro scenario labels"
            )

        keys = [
            "Date",
            "Indicator",
            "Available_Date",
            "Kind",
            "Scenario",
        ]

        if frame.duplicated(keys).any():

            raise ValueError(
                "Duplicate macro vintage records"
            )

        return frame

    def apply(
        self,
        source,
        request,
    ):

        frame = self.prepare(
            source
        )

        origin = pd.Timestamp(
            request.origin
        )

        origin_end = (
            origin
            + pd.offsets.MonthEnd(0)
        )

        result = frame.copy(
            deep=True
        )

        eligible = (
            result["Kind"].eq("projection")

            & result["Date"].gt(origin)

            & result["Available_Date"].le(
                origin_end
            )

            & result["Scenario"].eq(
                "baseline"
            )
        )

        modified = pd.Series(
            False,
            index=result.index,
        )

        reports = []

        for shock in request.shocks:

            matches = (
                eligible

                & result["Indicator"].eq(
                    shock.indicator
                )

                & result["Date"].between(
                    pd.Timestamp(shock.start),
                    pd.Timestamp(shock.end),
                )
            )

            candidates = result.loc[
                matches
            ]

            if candidates.empty:

                raise ValueError(
                    "No eligible projections for "
                    f"{shock.indicator}"
                )

            # Modify only the latest available
            # vintage for each target month.

            latest = candidates.groupby(
                ["Indicator", "Date"],
                sort=False,
            )["Available_Date"].idxmax()

            expected_months = pd.date_range(
                shock.start,
                shock.end,
                freq="MS",
            )

            available_months = set(
                result.loc[
                    latest,
                    "Date",
                ]
            )

            if available_months != set(
                expected_months
            ):

                raise ValueError(
                    "Incomplete projection coverage"
                )

            if modified.loc[
                latest
            ].any():

                raise ValueError(
                    "Overlapping macro assumptions"
                )

            original = result.loc[
                latest,
                "Value",
            ].copy()

            if shock.operation == "percentage":

                updated = original * (
                    1 + shock.magnitude / 100
                )

            else:

                updated = (
                    original
                    + shock.magnitude
                )

            if not np.isfinite(
                updated
            ).all():

                raise ValueError(
                    "Invalid shocked projection"
                )

            limits = self.bounds.get(
                shock.indicator
            )

            if limits is not None:

                lower, upper = limits

                if not updated.between(
                    lower,
                    upper,
                ).all():

                    raise ValueError(
                        "Shocked indicator outside "
                        "registered bounds"
                    )

            result.loc[
                latest,
                "Value",
            ] = updated

            modified.loc[
                latest
            ] = True

            reports.append({
                "shock_id": shock.shock_id,

                "indicator": shock.indicator,

                "operation": shock.operation,

                "magnitude": shock.magnitude,

                "affected_projections":
                    len(latest),

                "baseline_mean":
                    float(original.mean()),

                "scenario_mean":
                    float(updated.mean()),
            })

        pd.testing.assert_frame_equal(

            frame.loc[~modified],

            result.loc[~modified],
        )

        return result, reports
