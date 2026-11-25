
import json
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

import pandas as pd


def serialize_value(value: Any) -> str | None:

    if value is None or value is pd.NA:
        return None

    if pd.api.types.is_scalar(value):
        if pd.isna(value):
            return None

    if isinstance(value, (dict, list, tuple)):
        return json.dumps(
            value,
            default=str,
            ensure_ascii=False,
        )

    return str(value)


@dataclass(frozen=True)
class LedgerEntry:

    issue_id: str
    run_id: str
    rule_id: str
    filename: str

    row_reference: str
    column: str | None

    before: str | None
    after: str | None

    issue_type: str
    action: str
    reason: str

    confidence: float
    timestamp: str


class IssueLedger:

    VALID_ACTIONS = {
        "corrected",
        "removed",
        "flagged",
        "retained",
        "review",
        "aggregated",
    }

    def __init__(
        self,
        run_id: str | None = None,
    ):
        self.run_id = run_id or uuid4().hex
        self.entries: list[LedgerEntry] = []

    def log(
        self,
        rule_id: str,
        filename: str,
        row_reference: Any,
        column: str | None = None,
        before: Any = None,
        after: Any = None,
        issue_type: str = "unspecified",
        action: str = "review",
        reason: str = "",
        confidence: float = 1.0,
    ) -> LedgerEntry:

        if not 0 <= confidence <= 1:
            raise ValueError(
                "Confidence must be between 0 and 1."
            )

        if action not in self.VALID_ACTIONS:
            raise ValueError(
                f"Unsupported action: {action}"
            )

        entry = LedgerEntry(
            issue_id=uuid4().hex,
            run_id=self.run_id,
            rule_id=rule_id,
            filename=filename,
            row_reference=str(row_reference),
            column=column,
            before=serialize_value(before),
            after=serialize_value(after),
            issue_type=issue_type,
            action=action,
            reason=reason,
            confidence=float(confidence),
            timestamp=datetime.now(
                timezone.utc
            ).isoformat(),
        )

        self.entries.append(entry)

        return entry

    def to_dataframe(self) -> pd.DataFrame:

        columns = list(
            LedgerEntry.__dataclass_fields__
        )

        return pd.DataFrame(
            [asdict(entry) for entry in self.entries],
            columns=columns,
        )

    def summary(self) -> dict:

        by_rule = Counter(
            entry.rule_id
            for entry in self.entries
        )

        by_action = Counter(
            entry.action
            for entry in self.entries
        )

        by_file = Counter(
            entry.filename
            for entry in self.entries
        )

        by_issue_type = Counter(
            entry.issue_type
            for entry in self.entries
        )

        affected_rows = {
            (
                entry.filename,
                entry.row_reference,
            )
            for entry in self.entries
        }

        return {
            "run_id": self.run_id,
            "total_issues": len(self.entries),
            "unique_rows_affected": len(
                affected_rows
            ),
            "by_rule": dict(by_rule),
            "by_action": dict(by_action),
            "by_file": dict(by_file),
            "by_issue_type": dict(by_issue_type),
        }

    def save(self, path: Path) -> None:

        path = Path(path)

        path.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        self.to_dataframe().to_parquet(
            path,
            index=False,
        )

    def __len__(self) -> int:

        return len(self.entries)
