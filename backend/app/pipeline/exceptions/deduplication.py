
from collections import defaultdict

from app.pipeline.exceptions.contracts import (
    NormalizedException,
)

from app.pipeline.exceptions.identity import (
    exception_identity,
    group_identity,
    evidence_identity,
)

from app.pipeline.exceptions.prioritization import (
    SEVERITY_RANK,
    aggregate_evidence_status,
)


def canonical_key(model):

    return model.model_dump_json()


class ExceptionDeduplicator:

    def __init__(
        self,
        policy,
        maximum_evidence=1000,
    ):

        if maximum_evidence < 1:

            raise ValueError(
                "Invalid evidence limit"
            )

        self.policy = policy

        self.maximum_evidence = (
            maximum_evidence
        )

    @staticmethod
    def merge_impacts(signals):

        measurements = defaultdict(dict)

        for signal in signals:

            for impact in signal.impacts:

                key = (
                    impact.metric,
                    impact.unit,
                    impact.currency or "",
                )

                measurements[key][
                    impact.value
                ] = impact

        # Retain consistent measurements only.
        # Conflicting measurements remain visible
        # through the original source evidence.

        consistent = []

        conflicts = []

        for key, values in sorted(
            measurements.items()
        ):

            if len(values) == 1:

                consistent.append(
                    next(iter(values.values()))
                )

            else:

                conflicts.append(
                    key[0]
                )

        return tuple(consistent), conflicts

    def merge(self, identifier, signals):

        ordered = sorted(

            signals,

            key=lambda signal: (

                SEVERITY_RANK[
                    signal.severity
                ],

                canonical_key(signal),
            ),
        )

        reference = ordered[0]

        evidence_lookup = {}

        for signal in ordered:

            for item in signal.evidence:

                evidence_lookup[
                    evidence_identity(item)
                ] = item

        if (
            len(evidence_lookup)
            > self.maximum_evidence
        ):

            raise ValueError(
                "Exception evidence limit exceeded"
            )

        evidence = tuple(

            evidence_lookup[key]

            for key in sorted(
                evidence_lookup
            )
        )

        impacts, conflicts = (
            self.merge_impacts(ordered)
        )

        priority, reason = (
            self.policy.evaluate(reference)
        )

        description = reference.description

        if conflicts:

            description += (

                " Conflicting impact measurements "

                "require review: "

                + ", ".join(
                    sorted(set(conflicts))
                )

                + "."
            )

        return NormalizedException(

            exception_id=identifier,

            group_id=group_identity(
                reference
            ),

            source=reference.source,

            signal=reference.signal,

            title=reference.title,

            description=description,

            scope=reference.scope,

            severity=reference.severity,

            priority=priority,

            priority_reason=reason,

            evidence_status=(
                aggregate_evidence_status(
                    evidence
                )
            ),

            evidence=evidence,

            impacts=impacts,

            recommended_review=(
                reference.recommended_review
            ),

            duplicate_count=len(signals),
        )

    def run(self, signals):

        groups = defaultdict(list)

        for signal in signals:

            identifier = (
                exception_identity(signal)
            )

            groups[identifier].append(
                signal
            )

        return [

            self.merge(
                identifier,
                groups[identifier],
            )

            for identifier in sorted(groups)
        ]
