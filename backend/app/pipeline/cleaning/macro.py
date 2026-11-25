
import pandas as pd

from app.pipeline.cleaning.dates import DateNormalizer
from app.pipeline.cleaning.units import NumericNormalizer
from app.pipeline.cleaning.ledger import IssueLedger


class MacroCleaner:

    def __init__(
        self,
        bounds: dict | None = None,
        scale_factors: dict | None = None,
        maximum_forward_fill_gap: int = 1,
    ):

        self.bounds = bounds or {}
        self.scale_factors = scale_factors or {}

        self.maximum_forward_fill_gap = (
            maximum_forward_fill_gap
        )

        self.date_parser = DateNormalizer()
        self.numeric_parser = NumericNormalizer()

    def clean(
        self,
        dataframe: pd.DataFrame,
        ledger: IssueLedger,
        filename: str,
        date_column: str,
        indicator_columns: list[str],
        history_start: str = "2019-01-01",
        history_end: str = "2026-10-01",
        forecast_end: str = "2028-05-01",
    ) -> pd.DataFrame:

        required = {
            date_column,
            *indicator_columns,
        }

        if missing := required - set(dataframe.columns):
            raise KeyError(sorted(missing))

        normalized = self.date_parser.normalize(
            dataframe,
            ledger,
            filename,
            date_column=date_column,
        )

        valid = normalized[
            normalized["_date_status"].eq("valid")
        ].copy()

        start = pd.Timestamp(history_start)
        cutoff = pd.Timestamp(history_end)
        end = pd.Timestamp(forecast_end)

        if not start <= cutoff <= end:
            raise ValueError("Invalid macro date range")

        outside = ~valid["_parsed_date"].between(
            start, end
        )

        for idx in valid.index[outside]:

            ledger.log(
                rule_id="R10",
                filename=filename,
                row_reference=idx,
                issue_type="outside_macro_calendar",
                action="review",
                reason="Month outside configured period",
                confidence=1.0,
            )

        valid = valid.loc[~outside].copy()

        resolved = []

        for date, group in valid.groupby(
            "_parsed_date",
            sort=True,
        ):

            record = {"Date": date}

            for indicator in indicator_columns:

                candidates = []

                for idx, raw in group[indicator].items():

                    parsed = self.numeric_parser.parse(
                        raw
                    )

                    if parsed.value is None:

                        ledger.log(
                            rule_id="R10",
                            filename=filename,
                            row_reference=idx,
                            column=indicator,
                            before=raw,
                            after=None,
                            issue_type="invalid_macro_value",
                            action="review",
                            confidence=0.0,
                        )

                        continue

                    value = float(parsed.value)

                    factor = float(
                        self.scale_factors.get(
                            indicator, 1.0
                        )
                    )

                    if factor <= 0:
                        raise ValueError(
                            "Scale factor must be positive"
                        )

                    if factor != 1.0:

                        corrected = value * factor

                        ledger.log(
                            rule_id="R10",
                            filename=filename,
                            row_reference=idx,
                            column=indicator,
                            before=value,
                            after=corrected,
                            issue_type="macro_scale_correction",
                            action="corrected",
                            reason="Reviewed configured factor",
                            confidence=1.0,
                        )

                        value = corrected

                    if indicator in self.bounds:

                        lower, upper = (
                            self.bounds[indicator]
                        )

                        if not lower <= value <= upper:

                            ledger.log(
                                rule_id="R10",
                                filename=filename,
                                row_reference=idx,
                                column=indicator,
                                before=value,
                                after=None,
                                issue_type="macro_out_of_bounds",
                                action="review",
                                confidence=0.5,
                            )

                            continue

                    candidates.append(value)

                unique = sorted(set(candidates))

                if len(unique) == 1:

                    record[indicator] = unique[0]

                elif len(unique) > 1:

                    record[indicator] = pd.NA

                    ledger.log(
                        rule_id="R10",
                        filename=filename,
                        row_reference=str(date.date()),
                        column=indicator,
                        before=unique,
                        after=None,
                        issue_type="conflicting_macro_month",
                        action="review",
                        reason="Multiple conflicting values",
                        confidence=0.0,
                    )

                else:

                    record[indicator] = pd.NA

            if len(group) > 1:

                ledger.log(
                    rule_id="R10",
                    filename=filename,
                    row_reference=str(date.date()),
                    before=len(group),
                    after=1,
                    issue_type="duplicate_macro_month",
                    action="aggregated",
                    reason="Resolved indicators independently",
                    confidence=1.0,
                )

            resolved.append(record)

        monthly = pd.DataFrame(
            resolved,
            columns=[
                "Date",
                *indicator_columns,
            ],
        )

        monthly["Date"] = pd.to_datetime(
            monthly["Date"]
        )

        calendar = pd.DataFrame({
            "Date": pd.date_range(
                start,
                end,
                freq="MS",
            ),
        })

        result = calendar.merge(
            monthly,
            on="Date",
            how="left",
            validate="one_to_one",
        )

        history = result["Date"] <= cutoff

        result["data_period"] = "projection"

        result.loc[
            history,
            "data_period",
        ] = "historical"

        for indicator in indicator_columns:

            result[indicator] = pd.to_numeric(
                result[indicator],
                errors="coerce",
            ).astype("Float64")

            status_column = f"_{indicator}_status"

            result[status_column] = (
                result[indicator]
                .notna()
                .map({
                    True: "provided",
                    False: "missing",
                })
            )

            if self.maximum_forward_fill_gap <= 0:
                continue

            # Never fill forecast projections with
            # historical observations.
            historical = result.loc[
                history,
                indicator,
            ]

            # Do not fill explicit conflicting or
            # rejected observations automatically.
            provided_months = set(monthly["Date"])

            eligible = (
                ~result.loc[history, "Date"]
                .isin(provided_months)
            )

            filled = historical.ffill(
                limit=self.maximum_forward_fill_gap
            )

            changed = (
                historical.isna()
                & filled.notna()
                & eligible
            )

            for idx in changed.index[changed]:

                value = filled.loc[idx]

                result.at[idx, indicator] = value

                result.at[
                    idx, status_column
                ] = "imputed_causal"

                ledger.log(
                    rule_id="R10",
                    filename=filename,
                    row_reference=str(
                        result.at[idx, "Date"].date()
                    ),
                    column=indicator,
                    before=None,
                    after=value,
                    issue_type="missing_macro_month",
                    action="corrected",
                    reason="Past-value forward fill",
                    confidence=0.5,
                )

        return result
