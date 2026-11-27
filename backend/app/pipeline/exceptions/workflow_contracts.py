
from enum import Enum
from typing import Annotated

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    model_validator,
)

from app.pipeline.exceptions.contracts import (
    ExceptionStatus,
)


Actor = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=128,
    ),
]

Note = Annotated[
    str,
    StringConstraints(
        strip_whitespace=True,
        min_length=1,
        max_length=4000,
    ),
]


class WorkflowConflict(ValueError):
    pass


class WorkflowNotFound(ValueError):
    pass


class WorkflowIntegrityError(ValueError):
    pass


class WorkflowEvent(str, Enum):

    CREATED = "created"

    OBSERVED = "observed"

    RECURRENCE_DETECTED = "recurrence_detected"

    STATUS_CHANGED = "status_changed"

    OWNER_CHANGED = "owner_changed"

    NOTE_ADDED = "note_added"


class WorkflowContract(BaseModel):

    model_config = ConfigDict(
        frozen=True,
        extra="forbid",
    )


class TransitionRequest(WorkflowContract):

    target_status: ExceptionStatus

    expected_version: int = Field(
        ge=1,
        strict=True,
    )

    note: Note | None = None

    @model_validator(mode="after")
    def validate_resolution(self):

        if (
            self.target_status
            == ExceptionStatus.RESOLVED
            and self.note is None
        ):

            raise ValueError(
                "Resolution requires a note"
            )

        return self


class AssignmentRequest(WorkflowContract):

    owner: Actor | None = None

    expected_version: int = Field(
        ge=1,
        strict=True,
    )


class NoteRequest(WorkflowContract):

    text: Note

    expected_version: int = Field(
        ge=1,
        strict=True,
    )


ALLOWED_TRANSITIONS = {

    ExceptionStatus.OPEN: {

        ExceptionStatus.ACKNOWLEDGED,
    },

    ExceptionStatus.ACKNOWLEDGED: {

        ExceptionStatus.INVESTIGATING,

        ExceptionStatus.OPEN,
    },

    ExceptionStatus.INVESTIGATING: {

        ExceptionStatus.RESOLVED,

        ExceptionStatus.ACKNOWLEDGED,
    },

    ExceptionStatus.RESOLVED: {

        ExceptionStatus.OPEN,
    },
}


def validate_transition(
    current,
    target,
    note=None,
):

    current = ExceptionStatus(current)

    target = ExceptionStatus(target)

    if target not in ALLOWED_TRANSITIONS[
        current
    ]:

        raise WorkflowConflict(

            f"Invalid workflow transition: "

            f"{current.value} -> {target.value}"
        )

    if (

        target == ExceptionStatus.RESOLVED

        or current == ExceptionStatus.RESOLVED
    ):

        if note is None or not note.strip():

            raise WorkflowConflict(
                "Resolution or reopening "
                "requires an explanatory note"
            )

    return True
