
import re
from pathlib import Path

import pandas as pd
import yaml

from app.core.config import settings
from app.pipeline.cleaning.ledger import (
    IssueLedger,
)


def matching_key(value: str) -> str:

    return re.sub(
        r"\s+",
        " ",
        value.strip(),
    ).casefold()


class LabelNormalizer:

    def __init__(
        self,
        mappings: dict | None = None,
    ):
        self.mappings = mappings or {}

    @classmethod
    def from_config(
        cls,
        path: Path | None = None,
    ):

        path = path or (
            settings.BASE_DIR
            / "config"
            / "label_map.yaml"
        )

        with path.open(
            encoding="utf-8"
        ) as file:

            config = yaml.safe_load(file) or {}

        return cls(
            mappings=config.get(
                "columns", {}
            )
        )

    @staticmethod
    def build_lookup(
        aliases: dict,
        case_sensitive: bool = False,
    ) -> dict:

        lookup = {}

        for alias, canonical in aliases.items():

            canonical = str(canonical)

            for candidate in (
                str(alias),
                canonical,
            ):

                key = (
                    candidate.strip()
                    if case_sensitive
                    else matching_key(candidate)
                )

                if (
                    key in lookup
                    and lookup[key] != canonical
                ):
                    raise ValueError(
                        f"Conflicting alias: {alias}"
                    )

                lookup[key] = canonical

        return lookup

    def normalize(
        self,
        dataframe: pd.DataFrame,
        ledger: IssueLedger,
        filename: str,
    ) -> pd.DataFrame:

        if not dataframe.index.is_unique:
            raise ValueError(
                "Unique source row indices are required."
            )

        result = dataframe.copy(deep=True)

        for column, aliases in (
            self.mappings.items()
        ):

            if column not in result.columns:
                continue

            is_identifier = (
                column == "SKU_ID"
                or column.endswith("_ID")
            )

            lookup = self.build_lookup(
                aliases,
                case_sensitive=is_identifier,
            )

            result[column] = (
                result[column].astype("object")
            )

            for idx, raw in (
                result[column].items()
            ):

                if pd.isna(raw):
                    continue

                original = str(raw)

                normalized = original.strip()

                if not is_identifier:

                    normalized = re.sub(
                        r"\s+",
                        " ",
                        normalized,
                    )

                key = (
                    normalized
                    if is_identifier
                    else matching_key(normalized)
                )

                canonical = lookup.get(
                    key,
                    normalized,
                )

                if canonical != original:

                    ledger.log(
                        rule_id="R02",
                        filename=filename,
                        row_reference=idx,
                        column=column,
                        before=original,
                        after=canonical,
                        issue_type="label_normalization",
                        action="corrected",
                        reason=(
                            "Reviewed alias mapping"
                            if key in lookup
                            else "Whitespace normalization"
                        ),
                        confidence=1.0,
                    )

                    result.at[
                        idx, column
                    ] = canonical

        return result
