
import json
from threading import Lock

from app.core.config import settings
from app.pipeline.ingestion.runner import (
    IngestionRunner,
)


class PipelineBusyError(RuntimeError):
    pass


class IngestionService:

    def __init__(self):

        self.report_path = (
            settings.REPORTS_DIR
            / "profile_before.json"
        )

        self._lock = Lock()

    def run(self) -> dict:

        if not self._lock.acquire(
            blocking=False
        ):
            raise PipelineBusyError(
                "Ingestion is already running."
            )

        try:
            return IngestionRunner().run()

        finally:
            self._lock.release()

    def get_latest_report(self) -> dict | None:

        if not self.report_path.exists():
            return None

        with self.report_path.open(
            encoding="utf-8"
        ) as file:
            return json.load(file)


ingestion_service = IngestionService()
