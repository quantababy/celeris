
import calendar

import pandas as pd


REQUIRED_EVENT_COLUMNS = {
    "Event_ID",
    "Event_Name",
    "Start_Date",
    "End_Date",
}

SCOPE_COLUMNS = (
    "SKU_ID",
    "Region",
    "Product_Family",
)


def clean_text(value) -> str:

    if pd.isna(value):
        return ""

    return str(value).strip()


def is_wildcard(value) -> bool:

    return clean_text(value).casefold() in {
        "", "*", "all"
    }


class EventAttributor:

    def __init__(
        self,
        require_directional_agreement: bool = True,
        minimum_overlap_fraction: float = 0.10,
        allow_global_events: bool = False,
    ):

        if not 0 <= minimum_overlap_fraction <= 1:
            raise ValueError(
                "Overlap fraction must be between 0 and 1"
            )

        self.require_direction = (
            require_directional_agreement
        )

        self.minimum_overlap = (
            minimum_overlap_fraction
        )

        self.allow_global = allow_global_events

    def prepare(
        self,
        events: pd.DataFrame,
    ) -> pd.DataFrame:

        missing = (
            REQUIRED_EVENT_COLUMNS
            - set(events.columns)
        )

        if missing:
            raise KeyError(sorted(missing))

        result = events.copy(deep=True)

        for column in SCOPE_COLUMNS:

            if column not in result:
                result[column] = ""

        if "Expected_Direction" not in result:

            result["Expected_Direction"] = (
                "unknown"
            )

        result["Event_ID"] = (
            result["Event_ID"].map(clean_text)
        )

        if (
            result["Event_ID"].eq("").any()
            or result["Event_ID"].duplicated().any()
        ):

            raise ValueError(
                "Event IDs must be unique and nonempty"
            )

        for column in ("Start_Date", "End_Date"):

            result[column] = pd.to_datetime(
                result[column],
                format="ISO8601",
                errors="coerce",
                utc=True,
            ).dt.tz_convert(None).dt.normalize()

        if result[
            ["Start_Date", "End_Date"]
        ].isna().any().any():

            raise ValueError(
                "Invalid event dates"
            )

        if (
            result["End_Date"]
            < result["Start_Date"]
        ).any():

            raise ValueError(
                "Event ends before it starts"
            )

        result["Expected_Direction"] = (
            result["Expected_Direction"]
            .map(clean_text)
            .str.casefold()
        )

        allowed = {
            "increase",
            "decrease",
            "both",
            "unknown",
        }

        if not result[
            "Expected_Direction"
        ].isin(allowed).all():

            raise ValueError(
                "Unsupported event direction"
            )

        return result

    @staticmethod
    def overlap_fraction(
        month,
        start,
        end,
    ) -> float:

        month = pd.Timestamp(month)

        month_start = month.replace(day=1)

        days = calendar.monthrange(
            month.year,
            month.month,
        )[1]

        month_end = month_start.replace(
            day=days
        )

        overlap_start = max(
            month_start,
            pd.Timestamp(start),
        )

        overlap_end = min(
            month_end,
            pd.Timestamp(end),
        )

        if overlap_end < overlap_start:
            return 0.0

        overlap_days = (
            overlap_end - overlap_start
        ).days + 1

        return overlap_days / days

    def matches_scope(
        self,
        observation,
        event,
    ) -> bool:

        specified = 0

        for column in SCOPE_COLUMNS:

            target = event.get(column)

            if is_wildcard(target):
                continue

            specified += 1

            actual = observation.get(column)

            if clean_text(actual) == "":
                return False

            if column == "SKU_ID":

                if clean_text(actual) != clean_text(target):
                    return False

            elif (
                clean_text(actual).casefold()
                != clean_text(target).casefold()
            ):

                return False

        return (
            specified > 0
            or self.allow_global
        )

    @staticmethod
    def direction(observation) -> str:

        observed = observation.get(
            "Units_Observed"
        )

        baseline = observation.get(
            "seasonal_baseline"
        )

        if pd.isna(baseline):

            baseline = observation.get(
                "stat_baseline"
            )

        if (
            pd.isna(observed)
            or pd.isna(baseline)
        ):

            return "unknown"

        if observed > baseline:
            return "increase"

        if observed < baseline:
            return "decrease"

        return "neutral"

    def attribute(
        self,
        observations: pd.DataFrame,
        events: pd.DataFrame,
    ) -> pd.DataFrame:

        prepared = self.prepare(events)

        result = observations.copy(deep=True)

        event_rows = prepared.to_dict(
            orient="records"
        )

        matches = []

        for _, observation in result.iterrows():

            month = observation["Date"]

            direction = self.direction(
                observation
            )

            candidates = []

            for event in event_rows:

                if not self.matches_scope(
                    observation,
                    event,
                ):
                    continue

                overlap = self.overlap_fraction(
                    month,
                    event["Start_Date"],
                    event["End_Date"],
                )

                if (
                    overlap == 0
                    or overlap < self.minimum_overlap
                ):
                    continue

                expected = event[
                    "Expected_Direction"
                ]

                agreement = (
                    direction in {
                        "increase", "decrease"
                    }
                    and expected in {
                        direction, "both"
                    }
                )

                candidates.append({
                    "event_id": event["Event_ID"],
                    "event_name": clean_text(
                        event["Event_Name"]
                    ),
                    "overlap_fraction": round(
                        overlap, 6
                    ),
                    "direction_agreement": agreement,
                })

            candidates.sort(
                key=lambda item: (
                    item["direction_agreement"],
                    item["overlap_fraction"],
                    item["event_id"],
                ),
                reverse=True,
            )

            supported = [
                item
                for item in candidates
                if (
                    item["direction_agreement"]
                    or not self.require_direction
                )
            ]

            matches.append({
                "event_count": len(candidates),

                "event_ids": [
                    item["event_id"]
                    for item in candidates
                ],

                "supported_event_ids": [
                    item["event_id"]
                    for item in supported
                ],

                "event_evidence": candidates,

                "event_supported": bool(supported),
            })

        columns = [
            "event_count",
            "event_ids",
            "supported_event_ids",
            "event_evidence",
            "event_supported",
        ]

        evidence = pd.DataFrame(
            matches,
            columns=columns,
            index=result.index,
        )

        return pd.concat(
            [result, evidence],
            axis=1,
        )
