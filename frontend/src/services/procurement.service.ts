
import api from "./api";

import type {
  ProcurementBaseline,
  ProcurementPlanRequest,
  ProcurementManifest,
  ProcurementReport,
  ProcurementPriority,
  AvailableScenarios,
} from "../types/procurement";

export const procurementService = {

  async scenarios(signal?: AbortSignal) {
  const { data } =
    await api.get<AvailableScenarios>(
      "/procurement/scenarios",
      { signal },
    );

  return data;
},

  async baseline(signal?: AbortSignal) {
    const { data } =
      await api.get<ProcurementBaseline>(
        "/procurement/baseline",
        { signal },
      );

    return data;
  },

  async run(request: ProcurementPlanRequest) {
    const { data } =
      await api.post<ProcurementManifest>(
        "/procurement/run",
        request,
        { timeout: 0 },
      );

    return data;
  },

  async manifest(
    id: string,
    signal?: AbortSignal,
  ) {
    const { data } =
      await api.get<ProcurementManifest>(
        `/procurement/${encodeURIComponent(id)}`,
        { signal },
      );

    return data;
  },

  async report<T>(
    id: string,
    report: "recommendations" | "comparison",
    signal?: AbortSignal,
    limit = 25,
    offset = 0,
    priority?: ProcurementPriority,
  ) {
    const { data } =
      await api.get<ProcurementReport<T>>(
        `/procurement/${encodeURIComponent(id)}/results`,
        {
          signal,
          params: {
            report,
            limit,
            offset,
            priority,
          },
        },
      );

    return data;
  },
};
