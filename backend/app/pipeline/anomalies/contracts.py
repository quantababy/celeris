from pathlib import Path

import pandas as pd

from app.pipeline.ingestion.reader import CSVReader
from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)


def verify_fingerprint(
    path: Path,
    expected: dict,
) -> None:

    actual = fingerprint_file(path)

    if actual["sha256"] != expected["sha256"]:

        raise ValueError(
            f"Checksum mismatch: {path.name}"
        )


def safe_path(
    root: Path,
    relative: str,
) -> Path:

    root = root.resolve()
    path = (root / relative).resolve()

    if not path.is_relative_to(root):

        raise ValueError(
            "Path escapes artifact directory"
        )

    return path


def read_verified_artifact(
    root: Path,
    manifest: dict,
    name: str,
) -> pd.DataFrame:

    metadata = manifest.get(
        "artifacts", {}
    ).get(name)

    if metadata is None:

        raise FileNotFoundError(
            f"Upstream artifact missing: {name}"
        )

    path = safe_path(
        root,
        metadata["path"],
    )

    verify_fingerprint(
        path,
        metadata,
    )

    return pd.read_parquet(path)


def map_columns(
    frame: pd.DataFrame,
    mapping: dict,
    required: set[str],
) -> pd.DataFrame:

    rename = {
        source: target
        for target, source in mapping.items()
        if source in frame.columns
    }

    result = frame.rename(
        columns=rename
    ).copy()

    if not result.columns.is_unique:

        raise ValueError(
            "Source mapping creates duplicate columns"
        )

    missing = required - set(
        result.columns
    )

    if missing:

        raise ValueError(
            f"Missing source columns: {sorted(missing)}"
        )

    return result


def load_verified_source(
    raw_dir: Path,
    upstream: dict,
    source: str,
) -> pd.DataFrame | None:

    metadata = upstream.get(
        "source_fingerprints", {}
    ).get(source)

    if metadata is None:
        return None

    filename = metadata["filename"]

    if Path(filename).name != filename:

        raise ValueError(
            "Invalid source filename"
        )

    path = safe_path(
        raw_dir,
        filename,
    )

    verify_fingerprint(
        path,
        metadata,
    )

    frame = CSVReader().read(
        path
    ).dataframe

    verify_fingerprint(
        path,
        metadata,
    )

    return frame