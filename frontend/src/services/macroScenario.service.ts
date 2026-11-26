
import api from "./api";

import type {
  MacroBaseline,
  MacroScenarioRequest,
  MacroScenarioManifest,
} from "../types/macroScenario";

import type {
  ScenarioReport,
} from "../types/scenario";

export const macroScenarioService = {

  async baseline(signal?: AbortSignal) {
    const { data } =
      await api.get<MacroBaseline>(
        "/macro-scenarios/baseline",
        { signal },
      );

    return data;
  },

  async run(request: MacroScenarioRequest) {
    const { data } =
      await api.post<MacroScenarioManifest>(
        "/macro-scenarios/run",
        request,
        {
          timeout: 0,
        },
      );

    return data;
  },

  async report<T>(
    id: string,
    report: string,
    signal?: AbortSignal,
  ) {
    const { data } =
      await api.get<ScenarioReport<T>>(
        `/macro-scenarios/${id}/results`,
        {
          signal,

          params: {
            report,
            limit: 100,
          },
        },
      );

    return data;
  },
};
