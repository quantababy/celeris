
import pandas as pd

from app.pipeline.cleaning.dates import DateNormalizer
from app.pipeline.cleaning.ledger import IssueLedger


class LifecycleValidator:

    def __init__(
        self,
        minimum_persistence_months: int = 3,
    ):

        self.minimum_persistence_months = (
            minimum_persistence_months
        )

        self.parser = DateNormalizer()

    def month(self, value):

        return self.parser.parse(value).value

    def build_master(
        self,
        master: pd.DataFrame,
        sku_column: str = "SKU_ID",
        launch_column: str = "Launch_Date",
        eol_column: str = "EOL_Date",
    ) -> dict:

        required = {
            sku_column,
            launch_column,
            eol_column,
        }

        if missing := required - set(master.columns):
            raise KeyError(sorted(missing))

        if master[sku_column].duplicated().any():

            raise ValueError(
                "Master contains duplicate SKU identifiers"
            )

        result = {}

        for _, row in master.iterrows():

            launch_result = self.parser.parse(
                row[launch_column]
            )

            eol_result = self.parser.parse(
                row[eol_column]
            )

            launch = launch_result.value
            eol = eol_result.value

            valid = (
                launch_result.status == "valid"
                and eol_result.status in {
                    "valid", "missing"
                }
                and (
                    eol is None
                    or (
                        launch is not None
                        and eol >= launch
                    )
                )
            )

            result[str(row[sku_column])] = {
                "launch": launch,
                "eol": eol,
                "valid": valid,
            }

        return result

    @staticmethod
    def longest_consecutive_run(dates) -> int:

        months = sorted({
            date.year * 12 + date.month
            for date in dates
            if pd.notna(date)
        })

        if not months:
            return 0

        longest = current = 1

        for left, right in zip(
            months, months[1:]
        ):

            current = (
                current + 1
                if right - left == 1
                else 1
            )

            longest = max(longest, current)

        return longest

    def inspect(
        self,
        transactions: pd.DataFrame,
        master: pd.DataFrame,
        ledger: IssueLedger,
        filename: str,
        sku_column: str = "SKU_ID",
        date_column: str = "_parsed_date",
        units_column: str = "Units_Observed",
    ) -> pd.DataFrame:

        if not transactions.index.is_unique:
            raise ValueError(
                "Unique row indices are required"
            )

        references = self.build_master(
            master,
            sku_column=sku_column,
        )

        result = transactions.copy(deep=True)

        result["_lifecycle_status"] = "active"

        result["_launch_date"] = pd.Series(
            pd.NaT,
            index=result.index,
            dtype="datetime64[ns]",
        )

        result["_eol_date"] = pd.Series(
            pd.NaT,
            index=result.index,
            dtype="datetime64[ns]",
        )

        for sku, group in result.groupby(
            sku_column,
            dropna=False,
        ):

            ref = references.get(str(sku))

            if ref is None or not ref["valid"]:

                status = (
                    "missing_master"
                    if ref is None
                    else "invalid_master"
                )

                result.loc[
                    group.index,
                    "_lifecycle_status",
                ] = status

                for idx in group.index:

                    ledger.log(
                        rule_id="R08",
                        filename=filename,
                        row_reference=idx,
                        issue_type=status,
                        action="review",
                        reason="Lifecycle could not be established",
                        confidence=0.0,
                    )

                continue

            launch = ref["launch"]
            eol = ref["eol"]

            result.loc[
                group.index,
                "_launch_date",
            ] = launch

            if eol is not None:

                result.loc[
                    group.index,
                    "_eol_date",
                ] = eol

            dates = pd.to_datetime(
                group[date_column],
                errors="coerce",
            )

            units = pd.to_numeric(
                group[units_column],
                errors="coerce",
            )

            invalid_dates = dates.isna()

            result.loc[
                group.index[invalid_dates],
                "_lifecycle_status",
            ] = "invalid_date"

            prelaunch = dates < launch

            post_eol = (
                dates > eol
                if eol is not None
                else pd.Series(
                    False,
                    index=group.index,
                )
            )

            outside = (
                prelaunch | post_eol
            ).fillna(False)

            positive_post = (
                post_eol & units.gt(0)
            ).fillna(False)

            continuity = self.longest_consecutive_run(
                dates.loc[positive_post]
            )

            persistent = (
                continuity
                >= self.minimum_persistence_months
            )

            for idx in group.index[outside]:

                if prelaunch.loc[idx]:

                    status = "pre_launch_review"

                elif (
                    persistent
                    and positive_post.loc[idx]
                ):

                    status = "possible_master_eol_error"

                else:

                    status = "post_eol_review"

                result.at[
                    idx, "_lifecycle_status"
                ] = status

                ledger.log(
                    rule_id="R08",
                    filename=filename,
                    row_reference=idx,
                    column=date_column,
                    before=dates.loc[idx],
                    after=dates.loc[idx],
                    issue_type=status,
                    action="review",
                    reason=(
                        f"Launch={launch}; EOL={eol}; "
                        f"Consecutive post-EOL sales "
                        f"months={continuity}"
                    ),
                    confidence=0.7 if persistent else 0.5,
                )

        return result
