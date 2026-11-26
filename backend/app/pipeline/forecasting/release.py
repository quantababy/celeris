
def evaluate_release(
    config,
    summary,
    cleaning,
    anomalies,
    features,
    backtests,
    submission_validation=None,
    calibration_verified=False,
):

    blockers = []

    if not config.get(
        "production_enabled",
        False,
    ):

        blockers.append(
            "Production release is disabled"
        )

    if not cleaning.get(
        "ready_for_forecasting",
        False,
    ):

        blockers.append(
            "WS1 cleaning release gate closed"
        )

    if not anomalies.get(
        "ready_for_features",
        False,
    ):

        blockers.append(
            "WS2 demand release gate closed"
        )

    if not features.get(
        "ready_for_training",
        False,
    ):

        blockers.append(
            "WS3 training release gate closed"
        )

    if not backtests.get(
        "ready_for_production",
        False,
    ):

        blockers.append(
            "Backtesting evidence not production verified"
        )

    if summary.get(
        "forecast_rows",
        0,
    ) <= 0:

        blockers.append(
            "No final forecast records"
        )

    for key, reason in [

        (
            "missing_point_forecasts",
            "Missing point forecasts",
        ),

        (
            "missing_intervals",
            "Missing prediction intervals",
        ),

        (
            "unverified_intervals",
            "Unverified prediction intervals",
        ),
    ]:

        if (
            key not in summary

            or summary[key] != 0
        ):

            blockers.append(reason)

    if not calibration_verified:

        blockers.append(
            "Independent calibration validation pending"
        )

    if not (
        submission_validation

        and submission_validation.get(
            "valid",
            False,
        )
    ):

        blockers.append(
            "Exact submission validation pending"
        )

    return {
        "production_ready": not blockers,

        "blockers": blockers,

        "calibration_verified":
            calibration_verified,
    }
