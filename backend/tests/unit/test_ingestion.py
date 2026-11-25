
import hashlib

import pytest

from app.pipeline.ingestion.fingerprint import (
    calculate_sha256,
    fingerprint_file,
)


def test_sha256(tmp_path):

    path = tmp_path / "sample.csv"
    content = b"SKU_ID,Units_Sold\nSKU001,100\n"

    path.write_bytes(content)

    expected = hashlib.sha256(content).hexdigest()

    assert calculate_sha256(path) == expected


def test_fingerprint_metadata(tmp_path):

    path = tmp_path / "sample.csv"
    path.write_text("SKU_ID,Units_Sold\nSKU001,100")

    result = fingerprint_file(path)

    assert result["filename"] == "sample.csv"
    assert result["size_bytes"] == path.stat().st_size
    assert len(result["sha256"]) == 64


def test_file_change_detected(tmp_path):

    path = tmp_path / "sample.csv"

    path.write_text("first version")
    first = calculate_sha256(path)

    path.write_text("second version")
    second = calculate_sha256(path)

    assert first != second


def test_missing_file(tmp_path):

    with pytest.raises(FileNotFoundError):
        fingerprint_file(tmp_path / "missing.csv")
