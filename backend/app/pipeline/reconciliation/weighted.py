
import numpy as np

from scipy.optimize import lsq_linear

from scipy.sparse import (
    diags,
    eye,
    vstack,
)


def reconcile_weighted(
    hierarchy,
    base_forecasts,
    bottom_prior,
    weights=None,
    regularization=1e-6,
    fixed_zero=None,
):

    S = hierarchy.matrix

    base = np.asarray(
        base_forecasts,
        dtype=float,
    )

    prior = np.asarray(
        bottom_prior,
        dtype=float,
    )

    n_nodes, n_bottom = S.shape

    if base.shape != (n_nodes,):

        raise ValueError(
            "Invalid aggregate forecast dimensions"
        )

    if prior.shape != (n_bottom,):

        raise ValueError(
            "Invalid bottom forecast dimensions"
        )

    if (
        not np.isfinite(prior).all()
        or (prior < 0).any()
    ):

        raise ValueError(
            "Invalid bottom prior"
        )

    if (
        np.isinf(base).any()
        or (base < 0).any()
    ):

        raise ValueError(
            "Invalid base forecasts"
        )

    if (
        not np.isfinite(regularization)
        or regularization <= 0
    ):

        raise ValueError(
            "Invalid regularization"
        )

    if weights is None:

        weights = np.ones(
            n_nodes
        )

    weights = np.asarray(
        weights,
        dtype=float,
    )

    if (
        weights.shape != (n_nodes,)

        or not np.isfinite(weights).all()

        or (weights <= 0).any()
    ):

        raise ValueError(
            "Invalid reconciliation weights"
        )

    if fixed_zero is None:

        fixed_zero = np.zeros(
            n_bottom,
            dtype=bool,
        )

    fixed_zero = np.asarray(
        fixed_zero
    )

    if (
        fixed_zero.shape != (n_bottom,)
        or fixed_zero.dtype != bool
    ):

        raise ValueError(
            "Invalid fixed-zero mask"
        )

    active = ~fixed_zero

    bottom = np.zeros(
        n_bottom,
        dtype=float,
    )

    if not active.any():

        return bottom, S @ bottom, {
            "status": "all_fixed_zero",
            "iterations": 0,
        }

    known = np.isfinite(base)

    observed = S[
        known
    ][:, active]

    precision = np.sqrt(
        weights[known]
    )

    weighted = (
        diags(precision) @ observed
    )

    shrinkage = np.sqrt(
        regularization
    )

    design = vstack(
        [
            weighted,

            shrinkage * eye(
                int(active.sum())
            ),
        ],
        format="csr",
    )

    response = np.concatenate([
        base[known] * precision,

        prior[active] * shrinkage,
    ])

    solution = lsq_linear(
        design,
        response,

        bounds=(0, np.inf),

        method="trf",

        lsmr_tol="auto",

        max_iter=500,

        tol=1e-8,
    )

    if not solution.success:

        raise RuntimeError(
            "Weighted reconciliation failed"
        )

    bottom[active] = np.maximum(
        solution.x,
        0,
    )

    aggregate = S @ bottom

    if not np.isfinite(
        aggregate
    ).all():

        raise ValueError(
            "Nonfinite reconciled forecasts"
        )

    diagnostics = {
        "status": "reconciled",

        "iterations": int(
            solution.nit
        ),

        "cost": float(
            solution.cost
        ),

        "known_base_forecasts":
            int(known.sum()),

        "fixed_zero_series":
            int(fixed_zero.sum()),
    }

    return (
        bottom,
        aggregate,
        diagnostics,
    )
