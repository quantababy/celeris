
import numpy as np


def observed_suffix(history):

    values = np.asarray(
        history,
        dtype=float,
    )

    invalid = (
        ~np.isfinite(values)
        | (values < 0)
    )

    positions = np.flatnonzero(
        invalid
    )

    if len(positions):

        # Unknown months cannot be interpreted
        # as periods without demand.
        values = values[
            positions[-1] + 1:
        ]

    return values


class IntermittentForecaster:

    def __init__(
        self,
        alpha=0.10,
        beta=0.10,
        minimum_observations=12,
        minimum_positive_orders=2,
    ):

        if not 0 < alpha <= 1:
            raise ValueError("Invalid alpha")

        if not 0 < beta <= 1:
            raise ValueError("Invalid beta")

        if minimum_observations < 1:
            raise ValueError(
                "Invalid minimum observations"
            )

        if minimum_positive_orders < 1:
            raise ValueError(
                "Invalid minimum positive orders"
            )

        self.alpha = alpha
        self.beta = beta

        self.minimum_observations = (
            minimum_observations
        )

        self.minimum_positive_orders = (
            minimum_positive_orders
        )

    def prepare(self, history):

        values = observed_suffix(
            history
        )

        positives = np.flatnonzero(
            values > 0
        )

        if len(values) < self.minimum_observations:

            return values, positives, False

        # A sufficiently observed all-zero
        # series can produce a zero forecast.
        if not len(positives):

            return values, positives, True

        if len(positives) < (
            self.minimum_positive_orders
        ):

            return values, positives, False

        return values, positives, True

    def croston(
        self,
        history,
        bias_corrected=False,
    ):

        values, positives, ready = (
            self.prepare(history)
        )

        if not ready:
            return np.nan

        if not len(positives):
            return 0.0

        first = positives[0]

        size = float(
            values[first]
        )

        interval = float(
            first + 1
        )

        last = first

        for index in positives[1:]:

            gap = index - last

            size = (
                self.alpha * values[index]
                + (1 - self.alpha) * size
            )

            interval = (
                self.alpha * gap
                + (1 - self.alpha) * interval
            )

            last = index

        estimate = size / interval

        if bias_corrected:

            estimate *= (
                1 - self.alpha / 2
            )

        return float(
            max(0, estimate)
        )

    def sba(self, history):

        return self.croston(
            history,
            bias_corrected=True,
        )

    def tsb(self, history):

        values, positives, ready = (
            self.prepare(history)
        )

        if not ready:
            return np.nan

        if not len(positives):
            return 0.0

        first = positives[0]

        size = float(
            values[first]
        )

        probability = (
            1.0 / (first + 1)
        )

        for value in values[first + 1:]:

            occurrence = float(
                value > 0
            )

            probability = (
                self.beta * occurrence
                + (1 - self.beta)
                * probability
            )

            if value > 0:

                size = (
                    self.alpha * value
                    + (1 - self.alpha) * size
                )

        return float(
            max(0, probability * size)
        )
