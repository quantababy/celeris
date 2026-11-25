
from typing import Any

from pydantic import BaseModel


class IngestionSummary(BaseModel):

    profiled_files: int
    failed_files: int
    invalid_files: int
    unregistered_files: int
    total_rows: int
    total_missing_cells: int
    total_exact_duplicates: int


class IngestionReport(BaseModel):

    run_id: str
    stage: str
    status: str

    started_at: str
    finished_at: str

    duration_seconds: float

    expected_files: int
    found_files: int

    missing_required_files: list[str]

    datasets: list[dict[str, Any]]
    failures: list[dict[str, Any]]

    summary: IngestionSummary
