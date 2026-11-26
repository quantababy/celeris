
import numpy as np
import pandas as pd


def summarize_impact(frame):

    baseline = pd.to_numeric(
        frame["Baseline_Units"],
        errors="raise",
    )

    scenario = pd.to_numeric(
        frame["Scenario_Units"],
        errors="raise",
    )

    paired = (
        baseline.notna()
        & scenario.notna()
        & np.isfinite(baseline)
        & np.isfinite(scenario)
    )

    count = len(frame)

    known = int(paired.sum())

    complete = (
        count > 0
        and known == count
    )

    baseline_known = (
        float(baseline[paired].sum())
        if known
        else None
    )

    scenario_known = (
        float(scenario[paired].sum())
        if known
        else None
    )

    delta = (
        scenario_known - baseline_known
        if known
        else None
    )

    return {
        "rows": count,

        "known_rows": known,

        "unknown_rows": count - known,

        "coverage": (
            known / count
            if count
            else None
        ),

        "affected_rows": int(
            frame["Shock_Count"].gt(0).sum()
        ),

        "baseline_known_units":
            baseline_known,

        "scenario_known_units":
            scenario_known,

        "known_delta_units":
            delta,

        "baseline_units": (
            baseline_known
            if complete
            else None
        ),

        "scenario_units": (
            scenario_known
            if complete
            else None
        ),

        "delta_units": (
            delta
            if complete
            else None
        ),

        "delta_pct": (
            delta / baseline_known * 100

            if complete and baseline_known > 0

            else None
        ),
    }


def compare_groups(frame, columns):

    records = []

    for key, group in frame.groupby(
        list(columns),
        sort=True,
        dropna=False,
    ):

        if not isinstance(key, tuple):
            key = (key,)

        records.append({
            **dict(zip(columns, key)),

            **summarize_impact(group),
        })

    return pd.DataFrame(records)


def scenario_comparison(frame):

    return {
        "summary": summarize_impact(
            frame
        ),

        "monthly": compare_groups(
            frame,
            ["Target_Date"],
        ),

        "families": compare_groups(
            frame,
            ["Product_Family"],
        ),

        "regions": compare_groups(
            frame,
            ["Region"],
        ),

        "series": compare_groups(
            frame,
            ["SKU_ID", "Region"],
        ),
    }
