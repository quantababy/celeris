
import re

from app.pipeline.exceptions.adapter_base import (
    ExceptionAdapter,
    optional_text,
    record_reference,
)

from app.pipeline.exceptions.source_registry import (
    ExceptionSourceIntegrityError,
)


ARTIFACT = "reports/issue_ledger.parquet"

REQUIRED_COLUMNS = (
    "issue_id",
    "rule_id",
    "filename",
    "row_reference",
    "column",
    "issue_type",
    "action",
    "reason",
    "confidence",
)

REVIEW_ACTIONS = {
    "review",
    "flagged",
}

KNOWN_ACTIONS = {
    "review",
    "flagged",
    "corrected",
    "removed",
    "retained",
    "aggregated",
}


def normalize_code(value):

    text = optional_text(value)

    if text is None:

        raise ExceptionSourceIntegrityError(
            "Missing quality issue type"
        )

    normalized = re.sub(
        r"[^a-z0-9]+",
        "_",
        text.casefold(),
    ).strip("_")

    return (
        "quality_" + normalized
    )[:128]


class QualityExceptionAdapter:

    def __init__(
        self,
        registry,
        maximum_rows=500000,
    ):

        self.registry = registry

        self.maximum_rows = maximum_rows

    def collect(
        self,
        root,
        manifest,
    ):

        frame, artifact = self.registry.read(

            source="data_quality",

            root=root,

            manifest=manifest,

            name=ARTIFACT,

            required_columns=REQUIRED_COLUMNS,

            maximum_rows=self.maximum_rows,
        )

        adapter = ExceptionAdapter(
            self.registry,
            artifact,
        )

        if frame["issue_id"].isna().any():

            raise ExceptionSourceIntegrityError(
                "Missing ledger issue identifier"
            )

        if frame["issue_id"].duplicated().any():

            raise ExceptionSourceIntegrityError(
                "Duplicate ledger issue identifier"
            )

        signals = []

        skipped = 0

        for row in frame.to_dict(
            orient="records"
        ):

            action = optional_text(
                row["action"]
            )

            if action not in KNOWN_ACTIONS:

                raise ExceptionSourceIntegrityError(
                    f"Unknown ledger action: {action}"
                )

            if action not in REVIEW_ACTIONS:

                skipped += 1

                continue

            filename = optional_text(
                row["filename"]
            )

            reference = optional_text(
                row["row_reference"]
            )

            rule = optional_text(
                row["rule_id"]
            )

            issue_type = optional_text(
                row["issue_type"]
            )

            if not all([
                filename,
                reference,
                rule,
                issue_type,
            ]):

                raise ExceptionSourceIntegrityError(
                    "Incomplete quality issue identity"
                )

            entity = record_reference(

                filename=filename,

                row_reference=reference,

                rule_id=rule,

                column=row["column"],

                issue_type=issue_type,
            )

            reason = (
                optional_text(row["reason"])
                or "Source cleaning issue requires review"
            )

            signal = normalize_code(
                issue_type
            )

            signals.append(

                adapter.build(

                    signal=signal,

                    title=(
                        "Data quality: "
                        + issue_type
                    )[:200],

                    description=(
                        f"Cleaning rule {rule}; "
                        f"file {filename}; "
                        f"record {reference}. "
                        f"{reason}"
                    )[:4000],

                    recommended_review=(
                        "Inspect the original cleaning "
                        "ledger and validate the affected "
                        "record before downstream use."
                    ),

                    reference=(
                        "issue_id:"
                        + str(row["issue_id"])
                    ),

                    entity_reference=entity,

                    severity=(
                        "medium"
                        if action == "flagged"
                        else "unknown"
                    ),

                    business_evidence_verified=False,
                )
            )

        return {

            "signals": signals,

            "source_rows": len(frame),

            "emitted_signals": len(signals),

            "skipped_rows": skipped,

            "run_id": artifact.run_id,

            "artifact": ARTIFACT,

            "provisional": artifact.provisional,
        }
