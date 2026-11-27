
from collections import Counter, defaultdict

from pathlib import Path

import yaml

from app.core.config import settings

from app.pipeline.exceptions.contracts import (
    ExceptionSignal,
)

from app.pipeline.exceptions.prioritization import (
    PriorityPolicy,
    PRIORITY_RANK,
    SEVERITY_RANK,
)

from app.pipeline.exceptions.deduplication import (
    ExceptionDeduplicator,
)


class ExceptionEngine:

    def __init__(
        self,
        config=None,
        config_path=None,
    ):

        if config is None:

            path = Path(

                config_path

                or settings.BASE_DIR

                / "config"

                / "exceptions.yaml"
            )

            config = yaml.safe_load(
                path.read_text(
                    encoding="utf-8"
                )
            )

        if not isinstance(config, dict):

            raise ValueError(
                "Invalid exception configuration"
            )

        self.config = config

        self.policy = PriorityPolicy(
            config.get(
                "priority", {}
            )
        )

        limits = config.get(
            "limits", {}
        )

        self.maximum_signals = limits.get(
            "maximum_input_signals",
            500000,
        )

        if self.maximum_signals < 1:

            raise ValueError(
                "Invalid signal limit"
            )

        self.deduplicator = (
            ExceptionDeduplicator(

                policy=self.policy,

                maximum_evidence=limits.get(

                    "maximum_evidence_per_exception",

                    1000,
                ),
            )
        )

    @staticmethod
    def sort_key(item):

        return (

            PRIORITY_RANK[item.priority],

            SEVERITY_RANK[item.severity],

            item.source.value,

            item.scope.sku or "",

            item.scope.region or "",

            item.signal,

            item.exception_id,
        )

    def group(self, exceptions):

        groups = defaultdict(list)

        for item in exceptions:

            groups[item.group_id].append(
                item
            )

        output = []

        for group_id, items in groups.items():

            ordered = sorted(
                items,
                key=self.sort_key,
            )

            first = ordered[0]

            output.append({

                "group_id": group_id,

                "sku": first.scope.sku,

                "region": first.scope.region,

                "exception_count": len(items),

                "maximum_priority":
                    first.priority.value,

                "sources": sorted({

                    item.source.value

                    for item in items
                }),

                "signals": sorted({

                    item.signal

                    for item in items
                }),

                "exception_ids": [

                    item.exception_id

                    for item in ordered
                ],

                "automatic_action": False,
            })

        return sorted(

            output,

            key=lambda group: (

                PRIORITY_RANK[
                    group["maximum_priority"]
                ],

                group["sku"] or "",

                group["region"] or "",

                group["group_id"],
            ),
        )

    def run(self, signals):

        normalized = []

        for item in signals:

            if (
                len(normalized)
                >= self.maximum_signals
            ):

                raise ValueError(
                    "Exception signal limit exceeded"
                )

            normalized.append(

                ExceptionSignal.model_validate(
                    item
                )
            )

        exceptions = (
            self.deduplicator.run(
                normalized
            )
        )

        exceptions.sort(
            key=self.sort_key
        )

        groups = self.group(
            exceptions
        )

        priority_counts = Counter(

            item.priority.value

            for item in exceptions
        )

        source_counts = Counter(

            item.source.value

            for item in exceptions
        )

        evidence_counts = Counter(

            item.evidence_status.value

            for item in exceptions
        )

        severity_counts = Counter(

            item.severity.value

            for item in exceptions
        )

        summary = {

            "input_signals":
                len(normalized),

            "unique_exceptions":
                len(exceptions),

            "duplicate_signals_removed": (

                len(normalized)

                - len(exceptions)
            ),

            "exception_groups":
                len(groups),

            "priority_counts":
                dict(priority_counts),

            "source_counts":
                dict(source_counts),

            "severity_counts":
                dict(severity_counts),

            "evidence_status_counts":
                dict(evidence_counts),

            "critical_exceptions":
                priority_counts["critical"],

            "high_priority_exceptions":
                priority_counts["high"],

            "evidence_references": sum(

                len(item.evidence)

                for item in exceptions
            ),

            "source_coverage_verified": False,

            "production_ready": False,

            "automatic_actions": False,
        }

        return {

            "summary": summary,

            "exceptions": [

                item.model_dump(
                    mode="json"
                )

                for item in exceptions
            ],

            "groups": groups,
        }
