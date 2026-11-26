
import math

from scipy.stats import norm


def calculate_safety_stock(
    policy,
    days,
    minimum_observations=30,
):

    if (
        not isinstance(days, int)

        or isinstance(days, bool)

        or days < 0
    ):

        raise ValueError(
            "Invalid safety stock horizon"
        )

    if days == 0:

        return {
            "units": 0,
            "method": policy.method,
            "horizon_days": 0,
            "service_level_verified": False,
        }

    if policy.method == "manual":

        return {

            "units": policy.manual_units,

            "method": "manual",

            "horizon_days": days,

            "service_level_verified": False,

            "evidence_reference":
                policy.evidence_reference,
        }

    if (
        policy.error_observations
        < minimum_observations
    ):

        raise ValueError(
            "Insufficient daily forecast error observations"
        )

    z_score = float(
        norm.ppf(
            policy.service_level
        )
    )

    deviation = (
        policy.daily_error_std
        * math.sqrt(days)
    )

    units = math.ceil(
        z_score * deviation
    )

    return {

        "units": units,

        "method": "normal_daily_error",

        "horizon_days": days,

        "service_level_assumption":
            policy.service_level,

        "z_score": z_score,

        "daily_error_std":
            policy.daily_error_std,

        "error_observations":
            policy.error_observations,

        "service_level_verified": False,

        "evidence_reference":
            policy.evidence_reference,

        "assumptions": [

            "Fixed replenishment horizon",

            "Independent daily forecast errors",

            "Approximately normal cumulative errors",
        ],
    }
