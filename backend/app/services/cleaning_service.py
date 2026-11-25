
from threading import Lock

from app.core.config import settings

from app.pipeline.cleaning.runner import (
    CleaningRunner,
)

from app.pipeline.cleaning.artifacts import (
    read_latest_manifest,
)


class CleaningBusyError(RuntimeError):
    pass


class CleaningService:

    def __init__(self):

        self._lock = Lock()

    def run(self) -> dict:

        if not self._lock.acquire(
            blocking=False
        ):

            raise CleaningBusyError(
                "Cleaning pipeline is already running"
            )

        try:

            return CleaningRunner().run()

        finally:

            self._lock.release()

    def latest(self) -> dict | None:

        return read_latest_manifest(
            settings.OUTPUT_DIR
        )


cleaning_service = CleaningService()
