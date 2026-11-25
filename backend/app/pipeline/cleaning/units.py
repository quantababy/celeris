
import math
import re
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

import pandas as pd

from app.pipeline.cleaning.ledger import (
    IssueLedger,
)


@dataclass(frozen=True)
class NumericParseResult:

    value: Decimal | None
    status: str


class NumericNormalizer:

    NUMBER_PATTERN = re.compile(
        r"^[+-]?(?:"
        r"\d{1,3}(?:,\d{3})+"
        r"|\d+"
        r"|\d*\.\d+"
        r")(?:\.\d+)?"
        r"(?:[eE][+-]?\d+)?$"
    )

    NULL_MARKERS = {
        "",
        "null",
        "none",
        "nan",
        "na",
        "n/a",
        "missing",
    }

    def parse(
        self,
        raw: Any,
    ) -> NumericParseResult:

        if pd.isna(raw):
            return NumericParseResult(
                None, "missing"
            )

        text = str(raw).strip()

        if text.casefold() in self.NULL_MARKERS:
            return NumericParseResult(
                None, "missing"
            )

        # Accounting-style negatives
        if (
            text.startswith("(")
            and text.endswith(")")
        ):
            text = "-" + text[1:-1].strip()

        if not self.NUMBER_PATTERN.fullmatch(
            text
        ):
            return NumericParseResult(
                None, "invalid_numeric"
            )

        try:
            value = Decimal(
                text.replace(",", "")
            )

        except InvalidOperation:
            return NumericParseResult(
                None, "invalid_numeric"
            )

        if not value.is_finite():
            return NumericParseResult(
                None, "non_finite"
            )

        try:
            float_value = float(value)

        except (OverflowError, ValueError):
            return NumericParseResult(
                None, "outside_numeric_range"
            )

        if not math.isfinite(float_value):
            return NumericParseResult(
                None, "outside_numeric_range"
            )

        if value != 0 and float_value == 0:
            return NumericParseResult(
                None, "outside_numeric_range"
            )

        return NumericParseResult(
            value, "valid"
        )

    def normalize_column(
        self,
        dataframe: pd.DataFrame,
        ledger: IssueLedger,
        filename: str,
        column: str,
        integer_expected: bool = False,
        non_negative_expected: bool = False,
    ) -> pd.DataFrame:

        if column not in dataframe.columns:
            raise KeyError(column)

        if not dataframe.index.is_unique:
            raise ValueError(
                "Unique source row indices are required."
            )

        result = dataframe.copy(deep=True)

        parsed_values = []
        statuses = []

        for idx, raw in result[column].items():

            parsed = self.parse(raw)

            value = parsed.value
            status = parsed.status

            if value is None:

                ledger.log(
                    rule_id="R05",
                    filename=filename,
                    row_reference=idx,
                    column=column,
                    before=raw,
                    after=raw,
                    issue_type=status,
                    action="review",
                    reason=(
                        "Numeric value cannot "
                        "be safely interpreted."
                    ),
                    confidence=0.0,
                )

                parsed_values.append(pd.NA)
                statuses.append(status)

                continue

            if (
                integer_expected
                and value != value.to_integral_value()
            ):
                status = "fractional_units"

            elif (
                non_negative_expected
                and value < 0
            ):
                status = "negative_value"

            if status != "valid":

                ledger.log(
                    rule_id="R05",
                    filename=filename,
                    row_reference=idx,
                    column=column,
                    before=raw,
                    after=raw,
                    issue_type=status,
                    action="review",
                    reason=(
                        "Potential business-rule "
                        "violation. Value preserved."
                    ),
                    confidence=0.5,
                )

            canonical = str(value)

            if str(raw) != canonical:

                ledger.log(
                    rule_id="R05",
                    filename=filename,
                    row_reference=idx,
                    column=column,
                    before=raw,
                    after=canonical,
                    issue_type="numeric_format",
                    action="corrected",
                    reason=(
                        "Parsed numeric representation "
                        "without changing its magnitude."
                    ),
                    confidence=1.0,
                )

            parsed_values.append(float(value))
            statuses.append(status)

        result[f"{column}_numeric"] = pd.array(
            parsed_values,
            dtype="Float64",
        )

        result[f"_{column}_status"] = statuses

        return result
