
import pytest

from pydantic import ValidationError

from app.pipeline.exceptions.contracts import (
    ExceptionScope,
    ExceptionSignal,
    EvidenceReference,
    ImpactMeasurement,
)

from app.pipeline.exceptions.identity import (
    exception_identity,
    group_identity,
)


def evidence(**changes):

    return {

        "source": "lifecycle",

        "run_id": "run-a",

        "artifact":
            "lifecycle/review_queue.parquet",

        "artifact_sha256": "a" * 64,

        "record_reference": "A:India:decline",

        "status": "provisional",

        "provisional": True,

        **changes,
    }


def signal(**changes):

    return {

        "source": "lifecycle",

        "signal": "declining_demand",

        "title": "Declining demand",

        "description":
            "Seasonally matched demand has declined",

        "scope": {

            "sku": "A",

            "region": "India",

            "period_start": "2026-05-01",

            "period_end": "2026-10-01",
        },

        "severity": "medium",

        "evidence": [evidence()],

        "recommended_review":
            "Investigate demand decline",

        **changes,
    }


def test_valid_exception_contract():

    item = ExceptionSignal.model_validate(
        signal()
    )

    assert item.scope.sku == "A"

    assert not item.automatic_action


def test_blank_identifier_rejected():

    with pytest.raises(ValidationError):

        ExceptionScope(sku="  ")


def test_invalid_period_rejected():

    with pytest.raises(ValidationError):

        ExceptionScope(

            period_start="2026-10-01",

            period_end="2026-01-01",
        )


def test_end_without_start_rejected():

    with pytest.raises(ValidationError):

        ExceptionScope(
            period_end="2026-10-01"
        )


@pytest.mark.parametrize(

    "path",

    [
        "../secret",
        "/absolute/path",
        "C:/private",
        "reports/../private",
    ],
)
def test_invalid_artifact_reference(path):

    with pytest.raises(ValidationError):

        EvidenceReference.model_validate(

            evidence(
                artifact=path
            )
        )


def test_invalid_hash_rejected():

    with pytest.raises(ValidationError):

        EvidenceReference.model_validate(

            evidence(
                artifact_sha256="invalid"
            )
        )


def test_provisional_verified_conflict():

    with pytest.raises(ValidationError):

        EvidenceReference.model_validate(

            evidence(
                status="verified"
            )
        )


def test_empty_evidence_rejected():

    with pytest.raises(ValidationError):

        ExceptionSignal.model_validate(

            signal(evidence=[])
        )


def test_evidence_source_mismatch():

    with pytest.raises(ValidationError):

        ExceptionSignal.model_validate(

            signal(

                evidence=[

                    evidence(
                        source="stockout"
                    )
                ],
            )
        )


@pytest.mark.parametrize(

    "value",

    [
        float("inf"),
        float("-inf"),
        float("nan"),
    ],
)
def test_nonfinite_impact_rejected(value):

    with pytest.raises(ValidationError):

        ImpactMeasurement(

            metric="demand_change",

            value=value,

            unit="units",
        )


def test_currency_required():

    with pytest.raises(ValidationError):

        ImpactMeasurement(

            metric="estimated_cost",

            value=100,

            unit="currency",
        )


def test_currency_measurement():

    result = ImpactMeasurement(

        metric="estimated_cost",

        value=100,

        unit="currency",

        currency="INR",
    )

    assert result.currency == "INR"


def test_automatic_action_rejected():

    with pytest.raises(ValidationError):

        ExceptionSignal.model_validate(

            signal(
                automatic_action=True
            )
        )


def test_stable_exception_identity():

    first = ExceptionSignal.model_validate(
        signal()
    )

    second = ExceptionSignal.model_validate(

        signal(

            evidence=[

                evidence(run_id="run-b")
            ],
        )
    )

    assert exception_identity(first) == (
        exception_identity(second)
    )


def test_scope_changes_identity():

    first = ExceptionSignal.model_validate(
        signal()
    )

    second = first.model_copy(
        update={

            "scope": ExceptionScope(

                sku="A",

                region="Europe",
            ),
        },
    )

    assert exception_identity(first) != (
        exception_identity(second)
    )


def test_grouping_across_signals():

    first = ExceptionSignal.model_validate(
        signal()
    )

    second = ExceptionSignal.model_validate(

        signal(
            signal="approaching_eol"
        )
    )

    assert exception_identity(first) != (
        exception_identity(second)
    )

    assert group_identity(first) == (
        group_identity(second)
    )
