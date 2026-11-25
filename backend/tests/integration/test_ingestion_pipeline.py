
import json

import pytest

from app.pipeline.ingestion.reader import CSVReader
from app.pipeline.ingestion.registry import (
    DatasetRegistry,
)
from app.pipeline.ingestion.runner import (
    IngestionRunner,
)


def test_no_datasets(tmp_path):

    raw = tmp_path / "raw"
    raw.mkdir()

    outputs = tmp_path / "reports"

    registry = DatasetRegistry(raw_dir=raw)

    report = IngestionRunner(
        registry=registry,
        report_dir=outputs,
    ).run()

    assert report["status"] == "awaiting_data"
    assert report["found_files"] == 0

    assert (
        outputs / "profile_before.json"
    ).exists()


def test_profile_real_csv_fixture(tmp_path):

    raw = tmp_path / "raw"
    raw.mkdir()

    source = raw / "train.csv"

    source.write_text(
        "Date,SKU_ID,Region,Units_Sold\n"
        "2026-01,0001,India,100\n"
        "2026-02,0001,India,200\n",
        encoding="utf-8",
    )

    original = source.read_bytes()

    registry = DatasetRegistry(raw_dir=raw)

    report = IngestionRunner(
        registry=registry,
        report_dir=tmp_path / "reports",
    ).run()

    assert report["status"] == "incomplete"
    assert report["summary"]["profiled_files"] == 1
    assert report["summary"]["total_rows"] == 2

    assert source.read_bytes() == original

    with (
        tmp_path
        / "reports"
        / "profile_before.json"
    ).open(encoding="utf-8") as file:

        saved = json.load(file)

    assert saved["run_id"] == report["run_id"]


def test_preserve_leading_zeros(tmp_path):

    source = tmp_path / "sample.csv"

    source.write_text(
        "SKU_ID,Units_Sold\n0001,10\n",
        encoding="utf-8",
    )

    result = CSVReader().read(source)

    assert (
        result.dataframe.iloc[0]["SKU_ID"]
        == "0001"
    )


def test_reject_duplicate_headers(tmp_path):

    source = tmp_path / "sample.csv"

    source.write_text(
        "SKU_ID,SKU_ID\nA,B\n",
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Duplicate column",
    ):
        CSVReader().read(source)


def test_reject_malformed_row(tmp_path):

    source = tmp_path / "sample.csv"

    source.write_text(
        "SKU_ID,Units_Sold\nA,10,extra\n",
        encoding="utf-8",
    )

    with pytest.raises(
        ValueError,
        match="Inconsistent field count",
    ):
        CSVReader().read(source)


def test_missing_required_columns(tmp_path):

    raw = tmp_path / "raw"
    raw.mkdir()

    (raw / "train.csv").write_text(
        "SKU_ID\nA\n",
        encoding="utf-8",
    )

    registry = DatasetRegistry(raw_dir=raw)

    report = IngestionRunner(
        registry=registry,
        report_dir=tmp_path / "reports",
    ).run()

    assert report["status"] == "validation_failed"
    assert report["summary"]["invalid_files"] == 1
