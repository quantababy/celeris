from pathlib import Path
from threading import Lock
from uuid import uuid4

from app.core.config import settings

from app.pipeline.exceptions.source_collector import (
    ExceptionSourceCollector,
)

from app.pipeline.exceptions.publication import (
    prepare_publication,
)

from app.pipeline.exceptions.workflow_database import (
    ExceptionWorkflowDatabase,
)

from app.pipeline.exceptions.workflow_service import (
    ExceptionWorkflowService,
)

from app.pipeline.exceptions.workflow_queries import (
    ExceptionWorkflowQueries,
)

from app.pipeline.exceptions.workflow_contracts import (
    WorkflowConflict,
)


class ExceptionService:

    def __init__(
        self,
        root=None,
        collector=None,
        database=None,
    ):

        self.root = Path(
            root or settings.OUTPUT_DIR
        )

        self.collector = (

            collector

            if collector is not None

            else ExceptionSourceCollector(
                root=self.root
            )
        )

        self.database = (

            database

            if database is not None

            else ExceptionWorkflowDatabase(

                self.root

                / "exceptions"

                / "exception_workflow.sqlite3"
            )
        )

        self.workflow = ExceptionWorkflowService(
            database=self.database
        )

        self.queries = ExceptionWorkflowQueries(
            self.database
        )

        self.lock = Lock()

    def run(
        self,
        allow_provisional=False,
        procurement_plan_id=None,
    ):

        if not isinstance(
            allow_provisional,
            bool,
        ):

            raise ValueError(
                "Invalid provisional authorization"
            )

        if not self.lock.acquire(
            blocking=False
        ):

            raise WorkflowConflict(
                "Exception collection already running"
            )

        try:

            collection = self.collector.collect(

                allow_provisional=allow_provisional,

                procurement_plan_id=procurement_plan_id,
            )

            prepared = prepare_publication(
                collection
            )

            result = self.workflow.ingest(

                uuid4().hex,

                prepared,
            )

            return {

                **result,

                "analytical_summary":
                    prepared["summary"],

                "source_coverage":
                    prepared["source_coverage"],

                "coverage_gaps":
                    prepared["coverage_gaps"],

                "content_sha256":
                    prepared["publication"][
                        "content_sha256"
                    ],

                "production_ready": False,

                "automatic_actions": False,
            }

        finally:

            self.lock.release()

    def status(self):

        latest = self.queries.latest_projected()

        return {

            "collection_running":
                self.lock.locked(),

            "publication_available":
                latest is not None,

            "latest_publication_id": (

                latest["run_id"]

                if latest is not None

                else None
            ),

            "workflow_storage_available": True,

            "upstream_currentness_verified": False,

            "production_ready": False,

            "automatic_actions": False,
        }

    def summary(self):

        return self.queries.summary()

    def cases(self, **filters):

        return self.workflow.list_cases(
            **filters
        )

    def detail(self, exception_id):

        return self.workflow.get(
            exception_id
        )

    def history(
        self,
        exception_id,
        **pagination,
    ):

        return self.workflow.history(

            exception_id,

            **pagination,
        )

    def observations(
        self,
        exception_id,
        **pagination,
    ):

        return self.queries.observations(

            exception_id,

            **pagination,
        )

    def runs(self, **pagination):

        return self.queries.runs(
            **pagination
        )

    def verify_run(self, run_id):

        return self.queries.verify_run(
            run_id
        )

    def transition(
        self,
        exception_id,
        request,
        actor,
    ):

        return self.workflow.transition(

            exception_id,

            request,

            actor,
        )

    def assign(
        self,
        exception_id,
        request,
        actor,
    ):

        return self.workflow.assign(

            exception_id,

            request,

            actor,
        )

    def note(
        self,
        exception_id,
        request,
        actor,
    ):

        return self.workflow.note(

            exception_id,

            request,

            actor,
        )
