
import pytest

from pydantic import ValidationError

from app.pipeline.exceptions.workflow_contracts import (
    TransitionRequest,
    AssignmentRequest,
    NoteRequest,
    WorkflowConflict,
    validate_transition,
)


@pytest.mark.parametrize(

    "current,target",

    [

        ("open", "acknowledged"),

        ("acknowledged", "investigating"),

        ("acknowledged", "open"),

        ("investigating", "acknowledged"),

        ("investigating", "resolved"),

        ("resolved", "open"),
    ],
)
def test_allowed_transitions(current, target):

    assert validate_transition(

        current,

        target,

        "Reviewed supporting evidence",
    )


@pytest.mark.parametrize(

    "current,target",

    [

        ("open", "resolved"),

        ("open", "investigating"),

        ("resolved", "investigating"),

        ("resolved", "resolved"),

        ("investigating", "open"),

        ("acknowledged", "resolved"),
    ],
)
def test_invalid_transitions(current, target):

    with pytest.raises(WorkflowConflict):

        validate_transition(

            current,

            target,

            "Attempted invalid transition",
        )


def test_resolution_requires_note():

    with pytest.raises(ValidationError):

        TransitionRequest(

            target_status="resolved",

            expected_version=1,
        )


def test_reopen_requires_note():

    with pytest.raises(WorkflowConflict):

        validate_transition(

            "resolved",

            "open",
        )


def test_blank_note_rejected():

    with pytest.raises(ValidationError):

        NoteRequest(

            text="   ",

            expected_version=1,
        )


@pytest.mark.parametrize(

    "version",

    [0, -1, True, 1.5, "1"],
)
def test_invalid_version(version):

    with pytest.raises(ValidationError):

        TransitionRequest(

            target_status="acknowledged",

            expected_version=version,
        )


def test_unassignment_supported():

    request = AssignmentRequest(

        owner=None,

        expected_version=1,
    )

    assert request.owner is None


def test_blank_owner_rejected():

    with pytest.raises(ValidationError):

        AssignmentRequest(

            owner="   ",

            expected_version=1,
        )


def test_extra_fields_rejected():

    with pytest.raises(ValidationError):

        TransitionRequest(

            target_status="acknowledged",

            expected_version=1,

            automatic_action=True,
        )
