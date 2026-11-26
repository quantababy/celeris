
from pathlib import Path

import pandas as pd
import yaml

from app.core.config import settings

from app.pipeline.forecasting.contracts import (
    FORECAST_KEYS,
)

from app.pipeline.simulation.contracts import (
    ScenarioRequest,
)

from app.pipeline.simulation.demand_shocks import (
    DemandShockEngine,
)

from app.pipeline.simulation.comparison import (
    scenario_comparison,
)

from app.pipeline.simulation.sensitivity import (
    sensitivity_analysis,
)


class ScenarioEngine:

    def __init__(
        self,
        config=None,
        config_path=None,
    ):

        if config is None:

            path = Path(
                config_path
                or settings.BASE_DIR
                / "config"
                / "simulation.yaml"
            )

            config = yaml.safe_load(
                path.read_text(
                    encoding="utf-8"
                )
            )

        self.config = config

        self.shocks = DemandShockEngine(
            config=config
        )

    def run(
        self,
        baseline,
        request,
    ):

        if not isinstance(
            request,
            ScenarioRequest,
        ):

            request = ScenarioRequest.model_validate(
                request
            )

        scenario, shock_reports = (
            self.shocks.apply(
                baseline,
                request,
            )
        )

        expected = baseline[
            FORECAST_KEYS
        ].sort_values(
            FORECAST_KEYS
        ).reset_index(drop=True)

        actual = scenario[
            FORECAST_KEYS
        ].sort_values(
            FORECAST_KEYS
        ).reset_index(drop=True)

        pd.testing.assert_frame_equal(
            expected,
            actual,
            check_dtype=False,
        )

        reports = scenario_comparison(
            scenario
        )

        sensitivity_config = self.config.get(
            "sensitivity", {}
        )

        if sensitivity_config.get(
            "enabled", True
        ):

            sensitivity = sensitivity_analysis(
                self.shocks,
                baseline,
                request,
                scenario,

                maximum_assumptions=(
                    sensitivity_config.get(
                        "maximum_assumptions",
                        10,
                    )
                ),
            )

        else:

            sensitivity = sensitivity_analysis(
                self.shocks,
                baseline,
                request.model_copy(
                    update={"shocks": []}
                ),
                scenario,
            )

        return {
            "records": scenario,

            "summary": {
                **reports["summary"],

                "assumption_count":
                    len(request.shocks),

                "method":
                    "planner_assumption",

                "production_ready":
                    False,
            },

            "monthly": reports["monthly"],

            "families": reports["families"],

            "regions": reports["regions"],

            "series": reports["series"],

            "sensitivity": sensitivity,

            "shock_reports": shock_reports,
        }
