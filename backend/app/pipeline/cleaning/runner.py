
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pandas as pd
import yaml

from app.core.config import settings

from app.pipeline.ingestion.reader import CSVReader
from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)
from app.pipeline.ingestion.profiler import (
    DataProfiler,
)

from app.pipeline.cleaning.ledger import IssueLedger
from app.pipeline.cleaning.dates import DateNormalizer
from app.pipeline.cleaning.labels import LabelNormalizer
from app.pipeline.cleaning.dedup import DuplicateResolver
from app.pipeline.cleaning.units import NumericNormalizer
from app.pipeline.cleaning.prices import PriceReconciler
from app.pipeline.cleaning.lifecycle import LifecycleValidator
from app.pipeline.cleaning.grid import DemandGridBuilder
from app.pipeline.cleaning.macro import MacroCleaner

from app.pipeline.cleaning.aggregation import (
    SalesAggregator,
)

from app.pipeline.cleaning.artifacts import (
    ArtifactStore,
)


def load_yaml(path: Path) -> dict:

    with path.open(encoding="utf-8") as file:
        return yaml.safe_load(file) or {}


def rename_columns(
    dataframe: pd.DataFrame,
    mapping: dict,
    canonical: dict,
    required: set[str],
) -> pd.DataFrame:

    rename = {}

    for semantic, target in canonical.items():

        source = mapping.get(semantic, target)

        if source in dataframe.columns:
            rename[source] = target

        elif semantic in required:

            raise ValueError(
                f"Required column missing: {source}"
            )

    result = dataframe.rename(
        columns=rename
    ).copy()

    if not result.columns.is_unique:

        raise ValueError(
            "Column mapping creates duplicate columns"
        )

    return result


def parquet_safe(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:

    result = dataframe.copy()

    # Raw and canonical columns may contain mixed
    # Python objects after row-level normalization.
    # Preserve them as nullable strings for Parquet.
    for column in result.select_dtypes(
        include=["object"]
    ).columns:

        result[column] = (
            result[column].astype("string")
        )

    return result


def with_source_row(
    dataframe: pd.DataFrame,
) -> pd.DataFrame:

    result = dataframe.copy()

    result.insert(
        0,
        "source_row",
        result.index,
    )

    return result.reset_index(drop=True)


class CleaningRunner:

    def __init__(
        self,
        raw_dir: Path | None = None,
        output_dir: Path | None = None,
        pipeline_config: Path | None = None,
        cleaning_config: Path | None = None,
    ):

        self.raw_dir = Path(
            raw_dir or settings.RAW_DIR
        )

        self.output_dir = Path(
            output_dir or settings.OUTPUT_DIR
        )

        self.pipeline_path = Path(
            pipeline_config
            or settings.BASE_DIR
            / "config"
            / "pipeline.yaml"
        )

        self.cleaning_path = Path(
            cleaning_config
            or settings.BASE_DIR
            / "config"
            / "cleaning.yaml"
        )

        self.label_path = (
            settings.BASE_DIR
            / "config"
            / "label_map.yaml"
        )

        self.config = load_yaml(
            self.pipeline_path
        )

        self.rules = load_yaml(
            self.cleaning_path
        )

        self.reader = CSVReader()

        self.profiler = DataProfiler(
            sample_rows=0
        )

    def preflight(self) -> dict:

        files = (
            sorted(
                path
                for path in self.raw_dir.iterdir()
                if path.is_file()
                and path.suffix.lower() == ".csv"
            )
            if self.raw_dir.exists()
            else []
        )

        sources = self.config["sources"]

        missing = [
            name
            for name, filename in sources.items()
            if not filename
            or not (self.raw_dir / filename).is_file()
        ]

        return {
            "found_files": len(files),
            "expected_files": 7,
            "missing_sources": missing,
            "files": [path.name for path in files],
        }

    def load_sources(self) -> tuple[dict, dict]:

        frames = {}
        fingerprints = {}

        for name, filename in (
            self.config["sources"].items()
        ):

            if not filename:
                continue

            if Path(filename).name != filename:

                raise ValueError(
                    "Source must be a simple filename"
                )

            path = self.raw_dir / filename

            if not path.is_file():

                raise FileNotFoundError(filename)

            before = fingerprint_file(path)

            frame = self.reader.read(path).dataframe

            if frame.empty:

                raise ValueError(
                    f"Empty source dataset: {filename}"
                )

            after = fingerprint_file(path)

            if before["sha256"] != after["sha256"]:

                raise RuntimeError(
                    f"Source changed: {filename}"
                )

            frames[name] = frame

            fingerprints[name] = before

        return frames, fingerprints

    def standardize_sales(
        self,
        dataframe: pd.DataFrame,
    ) -> pd.DataFrame:

        return rename_columns(
            dataframe,
            self.config["columns"]["sales"],
            {
                "date": "Date",
                "sku": "SKU_ID",
                "region": "Region",
                "record_id": "Record_ID",
                "timestamp": "Load_Timestamp",
                "customer": "Customer_Name",
                "units": "Units_Sold",
                "price": "Unit_Price",
                "revenue": "Revenue",
            },
            required={
                "date",
                "sku",
                "region",
                "record_id",
                "units",
                "price",
                "revenue",
            },
        )

    def standardize_master(
        self,
        dataframe: pd.DataFrame,
    ) -> pd.DataFrame:

        return rename_columns(
            dataframe,
            self.config["columns"]["master"],
            {
                "sku": "SKU_ID",
                "launch": "Launch_Date",
                "eol": "EOL_Date",
            },
            required={
                "sku", "launch", "eol"
            },
        )

    def standardize_test(
        self,
        dataframe: pd.DataFrame,
    ) -> pd.DataFrame:

        return rename_columns(
            dataframe,
            self.config["columns"]["test"],
            {
                "date": "Date",
                "sku": "SKU_ID",
                "region": "Region",
            },
            required={
                "date", "sku", "region"
            },
        )

    def clean_transactions(
        self,
        sales: pd.DataFrame,
        master: pd.DataFrame,
        ledger: IssueLedger,
    ) -> tuple[pd.DataFrame, dict]:

        filename = self.config["sources"]["sales"]

        date_config = self.rules.get(
            "dates", {}
        )

        normalizer = DateNormalizer(
            allow_excel_serial=date_config.get(
                "allow_excel_serial", False
            ),
            minimum_year=date_config.get(
                "minimum_year", 1900
            ),
            maximum_year=date_config.get(
                "maximum_year", 2100
            ),
        )

        # Resolve record identities before
        # overwriting dates or label values.
        sales = DuplicateResolver().resolve_record_ids(
            sales,
            ledger,
            filename,
        )

        sales = normalizer.normalize(
            sales,
            ledger,
            filename,
        )

        sales = LabelNormalizer.from_config(
            self.label_path
        ).normalize(
            sales,
            ledger,
            filename,
        )

        # Reject missing record identifiers
        # from downstream demand eligibility.
        missing_ids = ~sales["Record_ID"].map(
            SalesAggregator.valid_identifier
        )

        sales.loc[
            missing_ids,
            "_record_duplicate_status",
        ] = "unresolved"

        start = pd.Timestamp(
            self.config["history"]["start"]
        )

        end = pd.Timestamp(
            self.config["history"]["end"]
        )

        outside = (
            sales["_date_status"].eq("valid")
            & ~sales["_parsed_date"].between(
                start, end
            )
        )

        sales.loc[
            outside,
            "_date_status",
        ] = "outside_history"

        sales = DuplicateResolver().inspect_business_keys(
            sales,
            ledger,
            filename,
        )

        parser = NumericNormalizer()

        for column in (
            "Units_Sold",
            "Unit_Price",
            "Revenue",
        ):

            sales = parser.normalize_column(
                sales,
                ledger,
                filename,
                column,
                integer_expected=(
                    column == "Units_Sold"
                ),
                non_negative_expected=True,
            )

        price_config = self.rules.get(
            "price_reference", {}
        )

        reconciler = PriceReconciler(
            minimum_observations=price_config.get(
                "minimum_observations", 5
            ),
            minimum_support=price_config.get(
                "minimum_support", 0.8
            ),
            relative_tolerance=price_config.get(
                "relative_tolerance", 0.005
            ),
            absolute_tolerance=self.rules.get(
                "revenue", {}
            ).get(
                "absolute_tolerance", 0.01
            ),
            scale_factors=tuple(
                price_config.get(
                    "scale_factors",
                    [0.001, 0.01, 0.1, 10, 100, 1000],
                )
            ),

            # Event and FX contracts are not
            # integrated yet. Never auto-repair.
            auto_repair=False,
        )

        reference_candidates = sales[
            sales["_date_status"].eq("valid")
            & sales["_Units_Sold_status"].eq("valid")
            & sales["_Unit_Price_status"].eq("valid")
            & sales["_Revenue_status"].eq("valid")
            & ~sales["_record_duplicate_status"]
                .eq("unresolved")
        ]

        references = reconciler.build_reference(
            reference_candidates
        )

        sales = reconciler.reconcile(
            sales,
            references,
            ledger,
            filename,
        )

        # Values are not verified USD unless
        # the source currency contract confirms it.
        if (
            self.config["financial"].get("currency")
            != "USD"
        ):

            sales["Price_USD"] = pd.NA

            sales["Revenue_USD"] = pd.NA

            sales["_revenue_status"] = (
                "currency_unverified"
            )

        lifecycle = LifecycleValidator(
            minimum_persistence_months=self.rules.get(
                "lifecycle", {}
            ).get(
                "minimum_persistence_months", 3
            ),
        )

        sales = lifecycle.inspect(
            sales,
            master,
            ledger,
            filename,
        )

        return sales, references

    def make_grid(
        self,
        monthly: pd.DataFrame,
        test: pd.DataFrame,
        master: pd.DataFrame,
        unresolved: pd.DataFrame,
        ledger: IssueLedger,
    ) -> pd.DataFrame:

        pairs = pd.concat(
            [
                monthly[["SKU_ID", "Region"]],
                test[["SKU_ID", "Region"]],
                unresolved[["SKU_ID", "Region"]],
            ],
            ignore_index=True,
        ).drop_duplicates()

        valid = (
            pairs["SKU_ID"].map(
                SalesAggregator.valid_identifier
            )
            & pairs["Region"].map(
                SalesAggregator.valid_identifier
            )
        )

        pairs = pairs.loc[valid].copy()

        lifecycle = LifecycleValidator()

        master_reference = lifecycle.build_master(
            master
        )

        # Do not trust structural boundaries where
        # observed sales conflict with lifecycle data.
        conflicted = unresolved.loc[
            unresolved["_lifecycle_status"]
            .isin([
                "pre_launch_review",
                "post_eol_review",
                "possible_master_eol_error",
            ]),
            "SKU_ID",
        ]

        for sku in conflicted:

            if str(sku) in master_reference:

                master_reference[str(sku)][
                    "valid"
                ] = False

        grid_config = self.rules.get(
            "demand_grid", {}
        )

        builder = DemandGridBuilder(
            supported_cycles=tuple(
                grid_config.get(
                    "supported_cycles",
                    [1, 2, 3, 6],
                )
            ),
            minimum_orders=grid_config.get(
                "minimum_orders", 6
            ),
            minimum_cycle_support=grid_config.get(
                "minimum_cycle_support", 0.9
            ),
            minimum_history_months=grid_config.get(
                "minimum_history_months", 12
            ),
            max_grid_rows=grid_config.get(
                "max_grid_rows", 2000000
            ),
        )

        # Avoid promoting absent months to zero
        # when unresolved sales may explain them.
        # Also defer cycle-based zeros until source
        # coverage and stockouts are verified.
        builder.minimum_orders = 10**9

        grid = builder.build(
            monthly,
            pairs,
            master_reference,
            ledger,
            history_start=self.config["history"]["start"],
            history_end=self.config["history"]["end"],
        )

        # Explicitly quarantined months remain unknown,
        # even if the master would classify them
        # as structural absences.
        excluded = unresolved.loc[
            unresolved["_date_status"].eq("valid"),
            ["_parsed_date", "SKU_ID", "Region"],
        ].rename(
            columns={"_parsed_date": "Date"}
        ).drop_duplicates()

        if not excluded.empty:

            excluded["_excluded_month"] = True

            grid = grid.merge(
                excluded,
                on=["Date", "SKU_ID", "Region"],
                how="left",
                validate="one_to_one",
            )

            mask = grid["_excluded_month"].eq(True)

            grid.loc[mask, "row_status"] = "unknown"

            grid.loc[
                mask,
                "Units_Observed",
            ] = pd.NA

            grid = grid.drop(
                columns="_excluded_month"
            )

        return grid

    def clean_macro(
        self,
        dataframe: pd.DataFrame,
        ledger: IssueLedger,
    ) -> pd.DataFrame:

        config = self.config["columns"]["macro"]

        indicators = config.get(
            "indicators", []
        )

        if not indicators:

            raise ValueError(
                "Macro indicator contract is not configured"
            )

        rules = self.rules.get(
            "macro", {}
        )

        cleaner = MacroCleaner(
            bounds=rules.get(
                "indicator_bounds", {}
            ),
            scale_factors=rules.get(
                "reviewed_scale_factors", {}
            ),
            maximum_forward_fill_gap=rules.get(
                "maximum_forward_fill_gap", 1
            ),
        )

        return cleaner.clean(
            dataframe,
            ledger,
            self.config["sources"]["macro"],
            date_column=config["date"],
            indicator_columns=indicators,
            history_start=self.config["history"]["start"],
            history_end=self.config["history"]["end"],
            forecast_end=self.config["forecast"]["end"],
        )

    def run(self) -> dict:

        run_id = uuid4().hex

        started = datetime.now(
            timezone.utc
        )

        store = ArtifactStore(
            self.output_dir,
            run_id,
        )

        ledger = IssueLedger(
            run_id=run_id
        )

        preflight = self.preflight()

        manifest = {
            "run_id": run_id,
            "stage": "WS1",
            "status": "running",
            "ready_for_forecasting": False,
            "started_at": started.isoformat(),
            "preflight": preflight,
            "source_fingerprints": {},
            "configuration_fingerprints": {
                "pipeline": fingerprint_file(
                    self.pipeline_path
                ),
                "cleaning": fingerprint_file(
                    self.cleaning_path
                ),
                "labels": fingerprint_file(
                    self.label_path
                ),
            },
            "summary": {},
            "blockers": [],
        }

        try:

            core = {"sales", "master", "test"}

            missing = set(
                preflight["missing_sources"]
            )

            if preflight["found_files"] == 0:

                manifest["status"] = "awaiting_data"

                manifest["blockers"].append(
                    "No original datasets available"
                )

            elif core & missing:

                manifest["status"] = "incomplete"

                manifest["blockers"].append(
                    "Core sales, master or test "
                    "source is missing"
                )

            else:

                self.execute(
                    store,
                    manifest,
                    ledger,
                )

        except Exception as error:

            manifest["status"] = "failed"

            manifest["blockers"].append(
                f"{type(error).__name__}: {error}"
            )

        finally:

            finished = datetime.now(
                timezone.utc
            )

            manifest["finished_at"] = (
                finished.isoformat()
            )

            manifest["duration_seconds"] = round(
                (finished - started).total_seconds(),
                4,
            )

        return store.publish(
            manifest
        )

    def execute(
        self,
        store: ArtifactStore,
        manifest: dict,
        ledger: IssueLedger,
    ) -> None:

        frames, fingerprints = (
            self.load_sources()
        )

        manifest["source_fingerprints"] = (
            fingerprints
        )

        before = {
            name: self.profiler.profile(
                frame,
                self.config["sources"][name],
            )
            for name, frame in frames.items()
        }

        store.write_json(
            "reports/profile_before.json",
            before,
        )

        sales = self.standardize_sales(
            frames["sales"]
        )

        master = self.standardize_master(
            frames["master"]
        )

        test = self.standardize_test(
            frames["test"]
        )

        labels = LabelNormalizer.from_config(
            self.label_path
        )

        master = labels.normalize(
            master,
            ledger,
            self.config["sources"]["master"],
        )

        test = labels.normalize(
            test,
            ledger,
            self.config["sources"]["test"],
        )

        test = DateNormalizer().normalize(
            test,
            ledger,
            self.config["sources"]["test"],
        )

        if not test["_date_status"].eq(
            "valid"
        ).all():

            raise ValueError(
                "Forecast keys contain invalid dates"
            )

        if test.duplicated(
            ["Date", "SKU_ID", "Region"]
        ).any():

            raise ValueError(
                "Forecast keys contain duplicates"
            )

        for column in ("SKU_ID", "Region"):

            if not test[column].map(
                SalesAggregator.valid_identifier
            ).all():

                raise ValueError(
                    f"Invalid forecast key: {column}"
                )

        if not test["_parsed_date"].between(
            pd.Timestamp(
                self.config["forecast"]["start"]
            ),
            pd.Timestamp(
                self.config["forecast"]["end"]
            ),
        ).all():

            raise ValueError(
                "Forecast keys outside forecast window"
            )

        transactions, references = (
            self.clean_transactions(
                sales,
                master,
                ledger,
            )
        )

        aggregator = SalesAggregator(
            allow_customer_splits=self.config.get(
                "allow_customer_split_aggregation",
                False,
            )
        )

        eligible, unresolved = aggregator.prepare(
            transactions,
            ledger,
            self.config["sources"]["sales"],
        )

        monthly = aggregator.aggregate(
            eligible,
            ledger,
            self.config["sources"]["sales"],
        )

        grid = self.make_grid(
            monthly,
            test,
            master,
            unresolved,
            ledger,
        )

        outputs = {
            "sales_transactions": with_source_row(
                transactions
            ),
            "sales_clean": monthly,
            "grid_full": grid,
            "sku_master_clean": master,
            "unresolved_records": with_source_row(
                unresolved
            ),
        }

        if "macro" in frames:

            outputs["macro_clean"] = (
                self.clean_macro(
                    frames["macro"],
                    ledger,
                )
            )

        # Detect sources modified while the
        # cleaning pipeline was running.
        for name, original in (
            fingerprints.items()
        ):

            current = fingerprint_file(
                self.raw_dir
                / self.config["sources"][name]
            )

            if current["sha256"] != original["sha256"]:

                raise RuntimeError(
                    f"Source changed during cleaning: {name}"
                )

        for name, dataframe in outputs.items():

            store.write_parquet(
                f"clean/{name}.parquet",
                parquet_safe(dataframe),
            )

        store.write_parquet(
            "reports/issue_ledger.parquet",
            parquet_safe(
                ledger.to_dataframe()
            ),
        )

        after = {
            name: self.profiler.profile(
                frame.astype("string"),
                f"{name}.parquet",
            )
            for name, frame in outputs.items()
        }

        store.write_json(
            "reports/profile_after.json",
            after,
        )

        # Reconcile row accounting.
        raw_rows = len(frames["sales"])

        retained_rows = len(transactions)

        removed_rows = raw_rows - retained_rows

        if retained_rows != len(eligible) + len(unresolved):

            raise AssertionError(
                "Transaction accounting mismatch"
            )

        if not monthly.empty:

            if int(
                monthly["transaction_count"].sum()
            ) != len(eligible):

                raise AssertionError(
                    "Aggregation accounting mismatch"
                )

        summary = {
            "raw_sales_rows": raw_rows,
            "retained_transactions": retained_rows,
            "removed_duplicates": removed_rows,
            "eligible_transactions": len(eligible),
            "unresolved_transactions": len(unresolved),
            "monthly_demand_rows": len(monthly),
            "grid_rows": len(grid),
            "price_references": len(references),
            "forecast_keys": len(test),
            "grid_status_counts": {
                str(key): int(value)
                for key, value
                in grid["row_status"]
                .value_counts().items()
            },
            "financial_status_counts": {
                str(key): int(value)
                for key, value
                in monthly["financial_status"]
                .value_counts().items()
            },
            "audit": ledger.summary(),
        }

        manifest["summary"] = summary

        store.write_json(
            "reports/dq_report.json",
            summary,
        )

        if manifest["preflight"]["missing_sources"]:

            manifest["blockers"].append(
                "Additional source datasets missing "
                "or not registered"
            )

        if not self.config.get(
            "contracts_confirmed", False
        ):

            manifest["blockers"].append(
                "Dataset contracts remain provisional"
            )

        if (
            self.config["financial"].get("currency")
            != "USD"
        ):

            manifest["blockers"].append(
                "Financial currency is unverified"
            )

        if len(unresolved):

            manifest["blockers"].append(
                f"{len(unresolved)} unresolved transactions"
            )

        # These dependencies remain outstanding even
        # when every source file is available.
        manifest["blockers"].extend([
            "Event-price and currency-error integration pending",
            "Stockout-aware demand reconstruction pending",
            "Original dataset validation pending",
        ])

        manifest["status"] = "completed_provisional"

        manifest["ready_for_forecasting"] = False


def main():

    parser = argparse.ArgumentParser(
        description="Celeris WS1 cleaning pipeline"
    )

    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=settings.RAW_DIR,
    )

    parser.add_argument(
        "--output-dir",
        type=Path,
        default=settings.OUTPUT_DIR,
    )

    parser.add_argument(
        "--config",
        type=Path,
        default=(
            settings.BASE_DIR
            / "config"
            / "pipeline.yaml"
        ),
    )

    args = parser.parse_args()

    manifest = CleaningRunner(
        raw_dir=args.raw_dir,
        output_dir=args.output_dir,
        pipeline_config=args.config,
    ).run()

    print(json.dumps(
        manifest,
        indent=2,
        ensure_ascii=False,
    ))

    if manifest["status"] == "failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
