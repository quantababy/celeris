
import pandas as pd

from app.pipeline.cleaning.ledger import (
    IssueLedger,
)


class DuplicateResolver:

    @staticmethod
    def _require_unique_index(
        dataframe: pd.DataFrame,
    ) -> None:

        if not dataframe.index.is_unique:
            raise ValueError(
                "Unique source row indices are required."
            )

    def resolve_record_ids(
        self,
        dataframe: pd.DataFrame,
        ledger: IssueLedger,
        filename: str,
        record_column: str = "Record_ID",
        timestamp_column: str = "Load_Timestamp",
    ) -> pd.DataFrame:

        self._require_unique_index(dataframe)

        result = dataframe.copy(deep=True)

        result["_record_duplicate_status"] = (
            "unique"
        )

        if record_column not in result.columns:
            return result

        identifiers = (
            result[record_column]
            .astype("string")
            .str.strip()
        )

        valid_ids = (
            identifiers.notna()
            & identifiers.ne("")
            & ~identifiers.str.casefold().isin({
                "null", "none", "nan", "n/a"
            })
        )

        repeated = (
            valid_ids
            & identifiers.duplicated(
                keep=False
            )
        )

        candidates = result.loc[repeated]

        groups = candidates.groupby(
            identifiers.loc[repeated],
            sort=False,
        )

        remove_indices = []

        for record_id, group in groups:

            timestamps = None

            if timestamp_column in group.columns:

                timestamps = pd.to_datetime(
                    group[timestamp_column],
                    format="ISO8601",
                    errors="coerce",
                    utc=True,
                )

            # Identical complete records can be
            # safely deduplicated.
            identical = (
                len(group.drop_duplicates()) == 1
            )

            if identical:

                keep = group.index[-1]

            elif (
                timestamps is not None
                and timestamps.notna().all()
            ):

                latest = timestamps.max()

                winners = timestamps[
                    timestamps.eq(latest)
                ].index

                if len(winners) != 1:

                    self._flag_group(
                        result,
                        group,
                        ledger,
                        filename,
                        record_column,
                        record_id,
                        "Conflicting latest timestamps",
                    )

                    continue

                keep = winners[0]

            else:

                self._flag_group(
                    result,
                    group,
                    ledger,
                    filename,
                    record_column,
                    record_id,
                    "Missing or invalid load timestamp",
                )

                continue

            result.at[
                keep,
                "_record_duplicate_status",
            ] = "latest_retained"

            for idx in group.index:

                if idx == keep:
                    continue

                ledger.log(
                    rule_id="R03",
                    filename=filename,
                    row_reference=idx,
                    column=record_column,
                    before=group.loc[idx].to_dict(),
                    after=None,
                    issue_type="duplicate_record_id",
                    action="removed",
                    reason=(
                        f"Retained source row {keep} "
                        f"for Record_ID {record_id}"
                    ),
                    confidence=1.0,
                )

                remove_indices.append(idx)

        return result.drop(
            index=remove_indices
        )

    @staticmethod
    def _flag_group(
        result,
        group,
        ledger,
        filename,
        record_column,
        record_id,
        reason,
    ):

        for idx in group.index:

            result.at[
                idx,
                "_record_duplicate_status",
            ] = "unresolved"

            ledger.log(
                rule_id="R03",
                filename=filename,
                row_reference=idx,
                column=record_column,
                before=record_id,
                after=record_id,
                issue_type="duplicate_conflict",
                action="review",
                reason=reason,
                confidence=0.0,
            )

    def inspect_business_keys(
        self,
        dataframe: pd.DataFrame,
        ledger: IssueLedger,
        filename: str,
        keys: tuple[str, ...] = (
            "Date",
            "SKU_ID",
            "Region",
        ),
    ) -> pd.DataFrame:

        self._require_unique_index(dataframe)

        result = dataframe.copy(deep=True)

        result["_business_key_status"] = (
            "unique"
        )

        missing_columns = (
            set(keys) - set(result.columns)
        )

        if missing_columns:
            raise KeyError(
                sorted(missing_columns)
            )

        valid_keys = pd.Series(
            True,
            index=result.index,
        )

        for key in keys:

            values = (
                result[key].astype("string")
                .str.strip()
            )

            valid_keys &= (
                values.notna()
                & values.ne("")
                & ~values.str.casefold().isin({
                    "null", "none", "nan", "n/a"
                })
            ).fillna(False)

        if "_date_status" in result.columns:
            valid_keys &= (
                result["_date_status"] == "valid"
            )

        result.loc[
            ~valid_keys,
            "_business_key_status",
        ] = "invalid_key"

        repeated = (
            valid_keys
            & result.duplicated(
                subset=list(keys),
                keep=False,
            )
        )

        groups = result.loc[
            repeated
        ].groupby(
            list(keys),
            sort=False,
            dropna=False,
        )

        for _, group in groups:

            customer_column = "Customer_Name"

            if customer_column in group.columns:

                customers = (
                    group[customer_column]
                    .astype("string")
                    .str.strip()
                )

                distinct = customers[
                    customers.notna()
                    & customers.ne("")
                ].nunique()

            else:
                distinct = 0

            status = (
                "possible_customer_split"
                if distinct > 1
                else "duplicate_key_review"
            )

            for idx in group.index:

                result.at[
                    idx,
                    "_business_key_status",
                ] = status

                ledger.log(
                    rule_id="R04",
                    filename=filename,
                    row_reference=idx,
                    column="|".join(keys),
                    before="repeated_business_key",
                    after="retained",
                    issue_type=status,
                    action="review",
                    reason=(
                        "Resolve transaction grain "
                        "before aggregation."
                    ),
                    confidence=0.5,
                )

        return result
