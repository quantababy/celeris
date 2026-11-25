
import hashlib
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def calculate_sha256(
    path: Path,
    chunk_size: int = 1024 * 1024,
) -> str:

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    digest = hashlib.sha256()

    with path.open("rb") as file:
        for chunk in iter(
            lambda: file.read(chunk_size), b""
        ):
            digest.update(chunk)

    return digest.hexdigest()


def fingerprint_file(path: Path) -> dict[str, Any]:

    path = Path(path)

    if not path.is_file():
        raise FileNotFoundError(path)

    before = path.stat()
    checksum = calculate_sha256(path)
    after = path.stat()

    if (
        before.st_size != after.st_size
        or before.st_mtime_ns != after.st_mtime_ns
    ):
        raise RuntimeError(
            f"File changed during fingerprinting: {path.name}"
        )

    return {
        "filename": path.name,
        "size_bytes": after.st_size,
        "sha256": checksum,
        "modified_at": datetime.fromtimestamp(
            after.st_mtime,
            tz=timezone.utc,
        ).isoformat(),
    }
