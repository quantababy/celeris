
from app.pipeline.exceptions.contracts import (
    Priority,
    Severity,
    EvidenceStatus,
)


PRIORITY_RANK = {

    Priority.CRITICAL: 0,

    Priority.HIGH: 1,

    Priority.MEDIUM: 2,

    Priority.REVIEW: 3,
}


SEVERITY_RANK = {

    Severity.CRITICAL: 0,

    Severity.HIGH: 1,

    Severity.MEDIUM: 2,

    Severity.LOW: 3,

    Severity.UNKNOWN: 4,
}


EVIDENCE_RANK = {

    EvidenceStatus.UNVERIFIED: 0,

    EvidenceStatus.PROVISIONAL: 1,

    EvidenceStatus.VERIFIED: 2,
}


class PriorityPolicy:

    def __init__(self, config):

        self.rules = {}

        self.default = Priority(
            config.get(
                "default_priority",
                "review",
            )
        )

        for priority in Priority:

            for signal in config.get(
                priority.value,
                [],
            ):

                if signal in self.rules:

                    raise ValueError(
                        f"Duplicate priority rule: {signal}"
                    )

                self.rules[signal] = priority

    def evaluate(self, signal):

        if signal.signal in self.rules:

            priority = self.rules[
                signal.signal
            ]

            reason = (

                f"Configured signal rule: "

                f"{signal.signal} -> "

                f"{priority.value}"
            )

        else:

            priority = self.default

            reason = (
                "Default review priority for "
                "unmapped exception signal"
            )

        # Keep severity distinct from priority.
        # Do not silently escalate using an
        # uncalibrated severity score.

        return priority, reason


def aggregate_evidence_status(evidence):

    if not evidence:

        raise ValueError(
            "Exception evidence cannot be empty"
        )

    # Conservative aggregation: mixed evidence
    # must not become fully verified.

    return min(

        (item.status for item in evidence),

        key=lambda status:
            EVIDENCE_RANK[status],
    )
