import pandas as pd

from app.pipeline.anomalies.taxonomy import (
    get_definition,
)


RULE_MAPPING = {
    "R06": "A08",
    "R07": "A09",
    "R03": "A10",
    "R08": "A11",
}


class QualityAnomalyExtractor:

    def extract(
        self,
        ledger: pd.DataFrame,
    ) -> pd.DataFrame:

        records = []

        for _, issue in ledger.iterrows():

            rule = str(issue.get("rule_id"))

            action = str(issue.get("action"))

            issue_type = str(
                issue.get("issue_type")
            )

            code = RULE_MAPPING.get(rule)

            if rule == "R01" and action == "review":
                code = "A10"

            if rule == "R05" and action == "review":
                code = "A10"

            if rule == "R04" and action == "review":
                code = "A10"

            if code is None:
                continue

            if issue_type == "price_event":
                continue

            definition = get_definition(code)

            resolution = (
                "confirmed_error"
                if action in {
                    "corrected", "removed"
                }
                else "review"
            )

            records.append({
                "issue_id": issue.get("issue_id"),

                "grain": "source_record",

                "filename": issue.get("filename"),

                "row_reference": issue.get(
                    "row_reference"
                ),

                "column": issue.get("column"),

                "final_anomaly": code,

                "final_category": (
                    definition.category.value
                ),

                "anomaly_title": definition.title,

                "issue_type": issue_type,

                "final_resolution": resolution,

                "action": action,

                "before": issue.get("before"),

                "after": issue.get("after"),

                "resolution_reason": issue.get(
                    "reason"
                ),

                "confidence": issue.get(
                    "confidence"
                ),
            })

        columns = [
            "issue_id",
            "grain",
            "filename",
            "row_reference",
            "column",
            "final_anomaly",
            "final_category",
            "anomaly_title",
            "issue_type",
            "final_resolution",
            "action",
            "before",
            "after",
            "resolution_reason",
            "confidence",
        ]

        return pd.DataFrame(
            records,
            columns=columns,
        )