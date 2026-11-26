
import api from "./api";

import type {
  ScenarioBaseline,
  ScenarioRequest,
  ScenarioManifest,
  ScenarioReport,
} from "../types/scenario";

export const scenarioService = {
  async baseline(signal?: AbortSignal) {
    const { data } =
      await api.get<ScenarioBaseline>(
        "/scenarios/baseline",
        { signal },
      );

    return data;
  },

  async run(request: ScenarioRequest) {
    const { data } =
      await api.post<ScenarioManifest>(
        "/scenarios/run",
        request,
        { timeout: 0 },
      );

    return data;
  },

  async manifest(
    scenarioId: string,
    signal?: AbortSignal,
  ) {
    const { data } =
      await api.get<ScenarioManifest>(
        `/scenarios/${scenarioId}`,
        { signal },
      );

    return data;
  },

  async report<T>(
    scenarioId: string,
    report: string,
    signal?: AbortSignal,
    limit = 100,
    offset = 0,
  ) {
    const { data } =
      await api.get<ScenarioReport<T>>(
        `/scenarios/${scenarioId}/results`,
        {
          signal,

          params: {
            report,
            limit,
            offset,
          },
        },
      );

    return data;
  },
};
