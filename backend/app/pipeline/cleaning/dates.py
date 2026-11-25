
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

import pandas as pd

from app.pipeline.cleaning.ledger import (
    IssueLedger,
)


@dataclass(frozen=True)
class DateParseResult:

    value: pd.Timestamp | None
    status: str
    source_format: str | None = None


class DateNormalizer:

    FORMATS = (
        (r"\d{4}-\d{2}", "%Y-%m"),
        (r"\d{4}/\d{2}", "%Y/%m"),
        (r"\d{4}-\d{2}-\d{2}", "%Y-%m-%d"),
        (r"\d{4}/\d{2}/\d{2}", "%Y/%m/%d"),
        (r"[A-Za-z]{3}-\d{2}", "%b-%y"),
        (r"[A-Za-z]{3}-\d{4}", "%b-%Y"),
        (r"\d{1,2}/\d{4}", "%m/%Y"),
        (r"\d{1,2}-\d{4}", "%m-%Y"),
    )

    def __init__(
        self,
        allow_excel_serial: bool = False,
        minimum_year: int = 1900,
        maximum_year: int = 2100,
    ):
        self.allow_excel_serial = (
            allow_excel_serial
        )

        self.minimum_year = minimum_year
        self.maximum_year = maximum_year

    def _finalize(
        self,
        value: datetime,
        source_format: str,
    ) -> DateParseResult:

        if not (
            self.minimum_year
            <= value.year
            <= self.maximum_year
        ):
            return DateParseResult(
                None,
                "outside_allowed_range",
                source_format,
            )

        normalized = pd.Timestamp(
            year=value.year,
            month=value.month,
            day=1,
        )

        return DateParseResult(
            normalized,
            "valid",
            source_format,
        )

    def parse(
        self,
        value: Any,
    ) -> DateParseResult:

        if pd.isna(value):
            return DateParseResult(
                None, "missing"
            )

        text = str(value).strip()

        if text.casefold() in {
            "", "null", "none", "nan", "n/a"
        }:
            return DateParseResult(
                None, "missing"
            )

        for pattern, fmt in self.FORMATS:

            if not re.fullmatch(pattern, text):
                continue

            try:
                return self._finalize(
                    datetime.strptime(text, fmt),
                    fmt,
                )

            except ValueError:
                return DateParseResult(
                    None, "invalid", fmt
                )

        # ISO timestamp
        if re.fullmatch(
            r"\d{4}-\d{2}-\d{2}[ T].+",
            text,
        ):
            try:
                parsed = datetime.fromisoformat(
                    text.replace("Z", "+00:00")
                )

                return self._finalize(
                    parsed,
                    "ISO_TIMESTAMP",
                )

            except ValueError:
                pass

        # Ambiguous day/month formats
        if re.fullmatch(
            r"\d{1,2}/\d{1,2}/\d{4}",
            text,
        ):

            candidates = []

            for fmt in (
                "%d/%m/%Y",
                "%m/%d/%Y",
            ):
                try:
                    candidate = datetime.strptime(
                        text, fmt
                    )

                    candidates.append(candidate)

                except ValueError:
                    continue

            candidates = list(set(candidates))

            if len(candidates) > 1:
                return DateParseResult(
                    None,
                    "ambiguous",
                )

            if len(candidates) == 1:
                return self._finalize(
                    candidates[0],
                    "UNAMBIGUOUS_SLASH_DATE",
                )

        # Excel serial dates are opt-in.
        if (
            self.allow_excel_serial
            and re.fullmatch(r"\d{1,5}", text)
        ):

            serial = int(text)

            if 61 <= serial <= 73415:

                parsed = (
                    datetime(1899, 12, 30)
                    + timedelta(days=serial)
                )

                return self._finalize(
                    parsed,
                    "EXCEL_SERIAL",
                )

        return DateParseResult(
            None,
            "invalid",
        )

    def normalize(
        self,
        dataframe: pd.DataFrame,
        ledger: IssueLedger,
        filename: str,
        date_column: str = "Date",
    ) -> pd.DataFrame:

        if date_column not in dataframe.columns:
            raise KeyError(date_column)

        if not dataframe.index.is_unique:
            raise ValueError(
                "Unique source row indices are required."
            )

        result = dataframe.copy(deep=True)

        result[date_column] = (
            result[date_column].astype("object")
        )

        for column in ("Year", "Month"):
            if column in result.columns:
                result[column] = (
                    result[column].astype("object")
                )

        parsed_dates = []
        statuses = []

        for idx, raw in (
            result[date_column].items()
        ):

            parsed = self.parse(raw)

            parsed_dates.append(parsed.value)
            statuses.append(parsed.status)

            if parsed.value is None:

                ledger.log(
                    rule_id="R01",
                    filename=filename,
                    row_reference=idx,
                    column=date_column,
                    before=raw,
                    after=raw,
                    issue_type=parsed.status,
                    action="review",
                    reason=(
                        "Date could not be safely "
                        "normalized."
                    ),
                    confidence=0.0,
                )

                continue

            canonical = parsed.value.strftime(
                "%Y-%m-%d"
            )

            if str(raw) != canonical:

                ledger.log(
                    rule_id="R01",
                    filename=filename,
                    row_reference=idx,
                    column=date_column,
                    before=raw,
                    after=canonical,
                    issue_type="date_format",
                    action="corrected",
                    reason=(
                        "Normalized delivery date "
                        "to month start."
                    ),
                    confidence=1.0,
                )

            result.at[
                idx, date_column
            ] = canonical

            # Date is authoritative.
            for column, expected in (
                ("Year", parsed.value.year),
                ("Month", parsed.value.month),
            ):

                if column not in result.columns:
                    continue

                old = result.at[idx, column]

                if str(old) != str(expected):

                    ledger.log(
                        rule_id="R01",
                        filename=filename,
                        row_reference=idx,
                        column=column,
                        before=old,
                        after=expected,
                        issue_type="date_component_mismatch",
                        action="corrected",
                        reason=(
                            "Recomputed from "
                            "authoritative Date."
                        ),
                        confidence=1.0,
                    )

                result.at[
                    idx, column
                ] = expected

        result["_parsed_date"] = pd.to_datetime(
            parsed_dates
        )

        result["_date_status"] = statuses

        return result
