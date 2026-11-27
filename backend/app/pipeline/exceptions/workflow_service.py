
from pydantic import TypeAdapter

from app.pipeline.exceptions.workflow_contracts import (
    Actor,
    TransitionRequest,
    AssignmentRequest,
    NoteRequest,
    WorkflowConflict,
    validate_transition,
)

from app.pipeline.exceptions.workflow_database import (
    ExceptionWorkflowDatabase,
)

from app.pipeline.exceptions.workflow_repository import (
    ExceptionWorkflowRepository,
    now,
)


ACTOR_VALIDATOR = TypeAdapter(
    Actor
)


class ExceptionWorkflowService:

    def __init__(
        self,
        database=None,
        repository=None,
    ):

        self.database = (

            database

            or ExceptionWorkflowDatabase()
        )

        self.repository = (

            repository

            or ExceptionWorkflowRepository(
                self.database
            )
        )

    @staticmethod
    def actor(value):

        actor = ACTOR_VALIDATOR.validate_python(
            value
        )

        if actor.casefold().startswith(
            "system:"
        ):

            raise ValueError(
                "Reserved system actor"
            )

        return actor

    def ingest(self, run_id, collection):

        return self.repository.ingest(

            run_id,

            collection,
        )

    def transition(
        self,
        exception_id,
        request,
        actor,
    ):

        actor = self.actor(actor)

        request = TransitionRequest.model_validate(
            request
        )

        timestamp = now()

        with self.database.transaction(
            write=True
        ) as connection:

            case = self.repository.get_case(

                connection,

                exception_id,
            )

            self.repository.check_version(

                case,

                request.expected_version,
            )

            target = request.target_status.value

            validate_transition(

                case["status"],

                target,

                request.note,
            )

            version = case["version"] + 1

            result = connection.execute(

                """
                UPDATE exception_cases
                SET

                    status = ?,

                    recurrence_pending = 0,

                    version = ?,

                    updated_at = ?

                WHERE exception_id = ?

                    AND version = ?
                """,

                (

                    target,

                    version,

                    timestamp,

                    exception_id,

                    request.expected_version,
                ),
            )

            if result.rowcount != 1:

                raise WorkflowConflict(
                    "Concurrent case modification"
                )

            if request.note:

                self.repository.add_note(

                    connection,

                    exception_id,

                    actor,

                    request.note,

                    version,

                    timestamp,
                )

            self.repository.add_event(

                connection,

                exception_id,

                "status_changed",

                actor,

                version,

                timestamp,

                previous_status=case["status"],

                new_status=target,

                details={

                    "note": request.note,

                    "automatic_action": False,
                },
            )

            return self.repository.get_case(

                connection,

                exception_id,
            )

    def assign(
        self,
        exception_id,
        request,
        actor,
    ):

        actor = self.actor(actor)

        request = AssignmentRequest.model_validate(
            request
        )

        timestamp = now()

        with self.database.transaction(
            write=True
        ) as connection:

            case = self.repository.get_case(

                connection,

                exception_id,
            )

            self.repository.check_version(

                case,

                request.expected_version,
            )

            if case["owner"] == request.owner:

                return case

            version = case["version"] + 1

            result = connection.execute(

                """
                UPDATE exception_cases
                SET

                    owner = ?,

                    version = ?,

                    updated_at = ?

                WHERE exception_id = ?

                    AND version = ?
                """,

                (

                    request.owner,

                    version,

                    timestamp,

                    exception_id,

                    request.expected_version,
                ),
            )

            if result.rowcount != 1:

                raise WorkflowConflict(
                    "Concurrent case modification"
                )

            self.repository.add_event(

                connection,

                exception_id,

                "owner_changed",

                actor,

                version,

                timestamp,

                details={

                    "previous_owner":
                        case["owner"],

                    "new_owner":
                        request.owner,
                },
            )

            return self.repository.get_case(

                connection,

                exception_id,
            )

    def note(
        self,
        exception_id,
        request,
        actor,
    ):

        actor = self.actor(actor)

        request = NoteRequest.model_validate(
            request
        )

        timestamp = now()

        with self.database.transaction(
            write=True
        ) as connection:

            case = self.repository.get_case(

                connection,

                exception_id,
            )

            self.repository.check_version(

                case,

                request.expected_version,
            )

            version = case["version"] + 1

            result = connection.execute(

                """
                UPDATE exception_cases
                SET

                    version = ?,

                    updated_at = ?

                WHERE exception_id = ?

                    AND version = ?
                """,

                (

                    version,

                    timestamp,

                    exception_id,

                    request.expected_version,
                ),
            )

            if result.rowcount != 1:

                raise WorkflowConflict(
                    "Concurrent case modification"
                )

            self.repository.add_note(

                connection,

                exception_id,

                actor,

                request.text,

                version,

                timestamp,
            )

            self.repository.add_event(

                connection,

                exception_id,

                "note_added",

                actor,

                version,

                timestamp,

                details={

                    "note": request.text,
                },
            )

            return self.repository.get_case(

                connection,

                exception_id,
            )

    def get(self, exception_id):

        return self.repository.detail(
            exception_id
        )

    def list_cases(self, **filters):

        return self.repository.list_cases(
            **filters
        )

    def history(
        self,
        exception_id,
        **pagination,
    ):

        return self.repository.history(

            exception_id,

            **pagination,
        )
