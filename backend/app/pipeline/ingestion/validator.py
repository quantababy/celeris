
from typing import Any

import pandas as pd

from app.pipeline.ingestion.registry import (
    DatasetDefinition,
)


class DatasetValidator:

    def validate(
        self,
        dataframe: pd.DataFrame,
        definition: DatasetDefinition,
    ) -> dict[str, Any]:

        errors = []
        warnings = []

        if dataframe.empty:
            errors.append({
                "code": "EMPTY_DATASET",
                "message": "Dataset contains no records.",
            })

        missing_columns = sorted(
            set(definition.required_columns)
            - set(dataframe.columns)
        )

        if missing_columns:
            errors.append({
                "code": "MISSING_COLUMNS",
                "message": (
                    "Required columns are missing."
                ),
                "columns": missing_columns,
            })

        duplicate_columns = (
            dataframe.columns[
                dataframe.columns.duplicated()
            ].tolist()
        )

        if duplicate_columns:
            errors.append({
                "code": "DUPLICATE_COLUMNS",
                "columns": duplicate_columns,
            })

        duplicate_rows = int(
            dataframe.duplicated().sum()
        )

        if duplicate_rows:
            warnings.append({
                "code": "DUPLICATE_ROWS",
                "count": duplicate_rows,
                "message": (
                    "Exact duplicate records detected."
                ),
            })

        key = list(definition.primary_key)

        if key and all(
            column in dataframe.columns
            for column in key
        ):

            key_duplicates = int(
                dataframe.duplicated(
                    subset=key
                ).sum()
            )

            if key_duplicates:
                warnings.append({
                    "code": "DUPLICATE_KEYS",
                    "count": key_duplicates,
                    "columns": key,
                    "message": (
                        "Repeated business keys require "
                        "cleaning-stage investigation."
                    ),
                })

            blank_keys = int(
                dataframe[key]
                .apply(
                    lambda col:
                    col.astype("string")
                    .str.strip()
                    .eq("")
                    .fillna(True)
                )
                .any(axis=1)
                .sum()
            )

            if blank_keys:
                warnings.append({
                    "code": "MISSING_KEY_VALUES",
                    "count": blank_keys,
                })

        return {
            "dataset": definition.name,
            "structurally_valid": not errors,
            "errors": errors,
            "warnings": warnings,
            "error_count": len(errors),
            "warning_count": len(warnings),
        }
