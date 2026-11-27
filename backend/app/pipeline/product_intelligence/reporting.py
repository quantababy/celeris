
import pandas as pd


QUEUE_COLUMNS = [
    "SKU_ID",
    "Region",
    "signal",
    "priority",
    "recommended_review",
    "automatic_action",
]

PRIORITY_ORDER = {
    "high": 0,
    "medium": 1,
    "review": 2,
}

FORECAST_SIGNALS = {
    "positive_post_eol_forecast": (
        "high",
        "Review positive demand after the verified EOL boundary",
    ),

    "positive_prelaunch_forecast": (
        "high",
        "Review demand forecast before product launch",
    ),

    "incomplete_forecast": (
        "medium",
        "Investigate missing forecast observations",
    ),

    "unverified_lifecycle": (
        "review",
        "Confirm lifecycle metadata before operational decisions",
    ),
}


def build_operational_queue(
    historical,
    exposure=None,
    coldstart=None,
):

    records = historical[
        QUEUE_COLUMNS
    ].to_dict(
        orient="records"
    )

    if exposure is not None:

        for row in exposure["items"].to_dict(
            orient="records"
        ):

            signals = str(
                row.get("review_signals", "")
            ).split("|")

            for signal in signals:

                if signal not in FORECAST_SIGNALS:
                    continue

                priority, action = (
                    FORECAST_SIGNALS[signal]
                )

                records.append({
                    "SKU_ID": row["SKU_ID"],
                    "Region": row["Region"],
                    "signal": signal,
                    "priority": priority,
                    "recommended_review": action,
                    "automatic_action": False,
                })

    if coldstart is not None:

        for row in coldstart["items"].to_dict(
            orient="records"
        ):

            if row["coldstart_status"] not in {
                "unknown_history",
                "insufficient_evidence",
            }:
                continue

            records.append({
                "SKU_ID": row["SKU_ID"],
                "Region": row["Region"],

                "signal":
                    "insufficient_coldstart_evidence",

                "priority":
                    "medium",

                "recommended_review":
                    "Review predecessor, peer and historical "
                    "forecast evidence",

                "automatic_action": False,
            })

    queue = pd.DataFrame(
        records,
        columns=QUEUE_COLUMNS,
    )

    if queue.empty:
        return queue

    queue["automatic_action"] = False

    queue["_rank"] = queue["priority"].map(
        PRIORITY_ORDER
    )

    if queue["_rank"].isna().any():

        raise ValueError(
            "Unknown operational review priority"
        )

    queue = queue.sort_values(
        [
            "_rank",
            "SKU_ID",
            "Region",
            "signal",
        ],
        kind="stable",
    )

    queue = queue.drop_duplicates(
        ["SKU_ID", "Region", "signal"],
        keep="first",
    )

    return queue.drop(
        columns="_rank"
    ).reset_index(drop=True)


def build_report_summary(
    historical,
    exposure,
    coldstart,
    queue,
    provenance,
    forecast_status,
):

    return {

        "lifecycle": historical["summary"],

        "stockouts": historical[
            "stockouts"
        ]["summary"],

        "forecast_exposure": (
            exposure["summary"]

            if exposure is not None

            else None
        ),

        "coldstart_evidence": (
            coldstart["summary"]

            if coldstart is not None

            else None
        ),

        "forecast_status": forecast_status,

        "review": {

            "total_signals": len(queue),

            "affected_series": len(
                queue[
                    ["SKU_ID", "Region"]
                ].drop_duplicates()
            ),

            "priority_counts": {

                str(key): int(value)

                for key, value in (
                    queue["priority"]
                    .value_counts()
                    .items()
                )
            },

            "signal_counts": {

                str(key): int(value)

                for key, value in (
                    queue["signal"]
                    .value_counts()
                    .items()
                )
            },
        },

        "provenance": provenance,

        "production_ready": False,

        "automatic_actions": False,
    }
