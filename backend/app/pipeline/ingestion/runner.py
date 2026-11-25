
import argparse
import json
import os
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from app.core.config import settings
from app.pipeline.ingestion.fingerprint import (
    fingerprint_file,
)
from app.pipeline.ingestion.profiler import (
    DataProfiler,
)
from app.pipeline.ingestion.reader import (
    CSVReader,
)
from app.pipeline.ingestion.registry import (
    DatasetRegistry,
)
from app.pipeline.ingestion.validator import (
    DatasetValidator,
)


def atomic_write_json(
    path: Path,
    data: dict,
) -> None:

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    temporary_path = None

    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=path.parent,
            suffix=".tmp",
            delete=False,
        ) as file:

            temporary_path = Path(file.name)

            json.dump(
                data,
                file,
                indent=2,
                ensure_ascii=False,
                allow_nan=False,
            )

        os.replace(temporary_path, path)

    finally:
        if (
            temporary_path is not None
            and temporary_path.exists()
        ):
            temporary_path.unlink()


class IngestionRunner:

    def __init__(
        self,
        registry: DatasetRegistry | None = None,
        report_dir: Path | None = None,
    ):

        self.registry = (
            registry or DatasetRegistry()
        )

        self.report_dir = (
            report_dir or settings.REPORTS_DIR
        )

        csv_config = self.registry.config.get(
            "csv", {}
        )

        profiling_config = (
            self.registry.config.get(
                "profiling", {}
            )
        )

        self.reader = CSVReader(
            encodings=csv_config.get("encodings"),
            delimiter=csv_config.get(
                "delimiter", ","
            ),
        )

        self.profiler = DataProfiler(
            top_values=profiling_config.get(
                "top_values", 20
            ),
            sample_rows=profiling_config.get(
                "sample_rows", 3
            ),
        )

        self.validator = DatasetValidator()

    def run(self) -> dict:

        started = datetime.now(timezone.utc)

        files = self.registry.discover()
        missing = self.registry.missing_required()

        report = {
            "run_id": uuid4().hex,
            "stage": "ingestion",
            "started_at": started.isoformat(),
            "status": "running",
            "expected_files": (
                self.registry.expected_count
            ),
            "found_files": len(files),
            "missing_required_files": missing,
            "datasets": [],
            "failures": [],
        }

        for path in files:

            try:
                definition = (
                    self.registry.identify(path)
                )

                fingerprint = fingerprint_file(path)

                result = self.reader.read(path)

                profile = self.profiler.profile(
                    result.dataframe,
                    filename=path.name,
                    primary_key=definition.primary_key,
                )

                validation = self.validator.validate(
                    result.dataframe,
                    definition,
                )

                after = fingerprint_file(path)

                if fingerprint["sha256"] != after["sha256"]:
                    raise RuntimeError(
                        "Source file changed during ingestion"
                    )

                report["datasets"].append({
                    "name": definition.name,
                    "registered": (
                        definition.name
                        in self.registry.datasets
                    ),
                    "fingerprint": fingerprint,
                    "encoding": result.encoding,
                    "profile": profile,
                    "validation": validation,
                })

            except Exception as error:

                report["failures"].append({
                    "filename": path.name,
                    "error_type": type(error).__name__,
                    "message": str(error),
                })

        datasets = report["datasets"]

        invalid_count = sum(
            not item["validation"]["structurally_valid"]
            for item in datasets
        )

        unregistered_count = sum(
            not item["registered"]
            for item in datasets
        )

        report["summary"] = {
            "profiled_files": len(datasets),
            "failed_files": len(report["failures"]),
            "invalid_files": invalid_count,
            "unregistered_files": unregistered_count,
            "total_rows": sum(
                item["profile"]["rows"]
                for item in datasets
            ),
            "total_missing_cells": sum(
                item["profile"]["missing_cells"]
                for item in datasets
            ),
            "total_exact_duplicates": sum(
                item["profile"]["exact_duplicate_rows"]
                for item in datasets
            ),
        }

        if not files:
            report["status"] = "awaiting_data"

        elif report["failures"] or invalid_count:
            report["status"] = "validation_failed"

        elif (
            missing
            or len(files)
            != self.registry.expected_count
        ):
            report["status"] = "incomplete"

        elif (
            not self.registry.strict
            or unregistered_count
            or len(self.registry.datasets)
            != self.registry.expected_count
        ):
            report["status"] = (
                "profiled_pending_schema_confirmation"
            )

        else:
            report["status"] = "structurally_valid"

        finished = datetime.now(timezone.utc)

        report["finished_at"] = finished.isoformat()

        report["duration_seconds"] = round(
            (finished - started).total_seconds(),
            4,
        )

        atomic_write_json(
            self.report_dir / "profile_before.json",
            report,
        )

        return report


def main():

    parser = argparse.ArgumentParser(
        description="Celeris ingestion pipeline"
    )

    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=settings.RAW_DIR,
    )

    parser.add_argument(
        "--report-dir",
        type=Path,
        default=settings.REPORTS_DIR,
    )

    args = parser.parse_args()

    registry = DatasetRegistry(
        raw_dir=args.raw_dir
    )

    report = IngestionRunner(
        registry=registry,
        report_dir=args.report_dir,
    ).run()

    print(json.dumps({
        "run_id": report["run_id"],
        "status": report["status"],
        "summary": report["summary"],
    }, indent=2))

    if report["status"] == "validation_failed":
        raise SystemExit(1)


if __name__ == "__main__":
    main()
