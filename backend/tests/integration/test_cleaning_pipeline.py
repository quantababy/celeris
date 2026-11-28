
import json

import pandas as pd
import pytest
import yaml

from app.core.config import settings

from app.pipeline.cleaning.runner import (
    CleaningRunner,
)

from app.pipeline.cleaning.artifacts import (
    read_latest_manifest,
)

from app.pipeline.ingestion.fingerprint import (
    calculate_sha256,
)


@pytest.fixture
def workspace(tmp_path):

    raw = tmp_path / "raw"

    raw.mkdir()

    outputs = tmp_path / "outputs"

    config_path = tmp_path / "pipeline.yaml"

    with (
        settings.BASE_DIR
        / "config"
        / "pipeline.yaml"
    ).open(encoding="utf-8") as file:

        config = yaml.safe_load(file)

    config["sources"] = {
        "sales": "train.csv",
        "test": "test.csv",
        "master": "sku_master.csv",
        "events": None,
        "stockouts": None,
        "macro": "macro.csv",
        "additional": None,
    }

    config["history"] = {
        "start": "2026-01-01",
        "end": "2026-10-01",
    }

    config["forecast"] = {
        "start": "2026-11-01",
        "end": "2028-05-01",
    }

    config["financial"]["currency"] = "USD"

    config[
        "allow_customer_split_aggregation"
    ] = True

    config["columns"]["macro"] = {
        "date": "Date",
        "indicators": ["PMI"],
    }

    config_path.write_text(
        yaml.safe_dump(config),
        encoding="utf-8",
    )

    runner = CleaningRunner(
        raw_dir=raw,
        output_dir=outputs,
        pipeline_config=config_path,
    )

    return raw, outputs, runner


def create_sources(raw):

    sales = pd.DataFrame({
        "Record_ID": [
            "R1", "R1", "R2", "R3",
            "R4", "R5", "R6", "R7",
        ],

        "Date": [
            "Jan-26", "2026/01",
            "2026-01", "Feb-26",
            "Mar-26", "Apr-26",
            "May-26", "Jun-26",
        ],

        "SKU_ID": ["0001"] * 8,

        "Region": [
            " India ",
            "India",
            "India",
            "India",
            "India",
            "India",
            "India",
            "India",
        ],

        "Customer_Name": [
            "X", "X", "Y", "X",
            "X", "X", "X", "X",
        ],

        "Units_Sold": [
            "90", "100", "200", "120",
            "140", "160", "180", "-50",
        ],

        "Unit_Price_USD": ["50"] * 8,

        "Revenue_USD": [
            "4500", "5000", "10000", "6000",
            "7000", "8000", "9000", "-2500",
        ],

        "Load_Timestamp": [
            "2026-01-01",
            "2026-01-02",
            "2026-01-03",
            "2026-02-01",
            "2026-03-01",
            "2026-04-01",
            "2026-05-01",
            "2026-06-01",
        ],
    })

    sales.to_csv(
        raw / "train.csv",
        index=False,
    )

    pd.DataFrame({
        "SKU_ID": ["0001"],
        "Launch_Date": ["2020-01"],
        "EOL_Date": [""],
    }).to_csv(
        raw / "sku_master.csv",
        index=False,
    )

    pd.DataFrame({
        "Date": ["2026-11"],
        "SKU_ID": ["0001"],
        "Region": ["India"],
    }).to_csv(
        raw / "test.csv",
        index=False,
    )

    pd.DataFrame({
        "Date": [
            "2026-01",
            "2026-03",
            "2026-11",
        ],
        "PMI": [
            "50",
            "52",
            "53",
        ],
    }).to_csv(
        raw / "macro.csv",
        index=False,
    )


def test_no_raw_data(workspace):

    raw, outputs, runner = workspace

    manifest = runner.run()

    assert manifest["status"] == "awaiting_data"

    assert not manifest["ready_for_forecasting"]

    assert not manifest["artifacts"]

    assert (
        outputs
        / "reports"
        / "cleaning_manifest.json"
    ).exists()


def test_incomplete_sources(workspace):

    raw, outputs, runner = workspace

    (raw / "train.csv").write_text(
        "SKU_ID\nA\n",
        encoding="utf-8",
    )

    manifest = runner.run()

    assert manifest["status"] == "incomplete"


def test_complete_cleaning_execution(workspace):

    raw, outputs, runner = workspace

    create_sources(raw)

    before = {
        path.name: calculate_sha256(path)
        for path in raw.glob("*.csv")
    }

    manifest = runner.run()

    assert manifest["status"] == (
        "completed_provisional"
    ), manifest["blockers"]

    summary = manifest["summary"]

    assert summary["raw_sales_rows"] == 8

    assert summary["removed_duplicates"] == 1

    assert summary["retained_transactions"] == 7

    assert summary["eligible_transactions"] == 6

    assert summary["unresolved_transactions"] == 1

    assert summary["monthly_demand_rows"] == 5

    assert summary["grid_rows"] == 10

    path = outputs / manifest["artifacts"][
        "clean/sales_clean.parquet"
    ]["path"]

    result = pd.read_parquet(path)

    january = result[
        result["Date"].eq(
            pd.Timestamp("2026-01-01")
        )
    ].iloc[0]

    assert january["Units_Observed"] == 300

    assert january["SKU_ID"] == "0001"

    assert not result.duplicated(
        ["Date", "SKU_ID", "Region"]
    ).any()

    grid_path = outputs / manifest["artifacts"][
        "clean/grid_full.parquet"
    ]["path"]

    grid = pd.read_parquet(grid_path)

    june = grid[
        grid["Date"].eq(
            pd.Timestamp("2026-06-01")
        )
    ].iloc[0]

    assert june["row_status"] == "unknown"

    assert pd.isna(june["Units_Observed"])

    after = {
        path.name: calculate_sha256(path)
        for path in raw.glob("*.csv")
    }

    assert before == after


def test_artifact_checksums(workspace):

    raw, outputs, runner = workspace

    create_sources(raw)

    manifest = runner.run()

    assert manifest["status"] == (
        "completed_provisional"
    )

    for metadata in manifest[
        "artifacts"
    ].values():

        path = outputs / metadata["path"]

        assert path.exists()

        assert calculate_sha256(path) == (
            metadata["sha256"]
        )


def test_run_isolation(workspace):

    raw, outputs, runner = workspace

    create_sources(raw)

    first = runner.run()

    second = runner.run()

    assert first["run_id"] != second["run_id"]

    assert first["status"] == (
        "completed_provisional"
    )

    assert second["status"] == (
        "completed_provisional"
    )

    first_path = outputs / first["artifacts"][
        "clean/sales_clean.parquet"
    ]["path"]

    second_path = outputs / second["artifacts"][
        "clean/sales_clean.parquet"
    ]["path"]

    assert first_path.exists()

    assert second_path.exists()

    assert first_path != second_path

    latest = read_latest_manifest(
        outputs
    )

    assert latest["run_id"] == second["run_id"]


def test_failed_run_publishes_failure(workspace):

    raw, outputs, runner = workspace

    create_sources(raw)

    (raw / "train.csv").write_text(
        "Invalid_Header\nvalue\n",
        encoding="utf-8",
    )

    manifest = runner.run()

    assert manifest["status"] == "failed"

    assert not manifest["ready_for_forecasting"]

    assert manifest["blockers"]

    latest = json.loads(
        (
            outputs
            / "reports"
            / "cleaning_manifest.json"
        ).read_text(encoding="utf-8")
    )

    assert latest["status"] == "failed"
