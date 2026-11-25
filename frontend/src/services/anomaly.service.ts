import api from "./api";

import type {
  AnomalyManifest,
  AnomalyFilters,
  AnomalyRow,
  QualityAnomaly,
  DemandPoint,
  PaginatedResponse,
  AnomalyDimensions,
} from "../types/anomalies";

export const anomalyService = {
  async report(signal?: AbortSignal) {

    const response =
      await api.get<AnomalyManifest>(
        "/anomalies/report",
        { signal }
      );

    return response.data;
  },

  async run() {

    const response =
      await api.post<AnomalyManifest>(
        "/anomalies/run",
        undefined,
        { timeout: 0 }
      );

    return response.data;
  },

  async register(
    params: AnomalyFilters,
    signal?: AbortSignal
  ) {

    const response = await api.get<
      PaginatedResponse<AnomalyRow>
    >(
      "/anomalies/register",
      { params, signal }
    );

    return response.data;
  },

  async quality(
    params: {
      run_id: string;
      limit: number;
      offset: number;
    },
    signal?: AbortSignal
  ) {

    const response = await api.get<
      PaginatedResponse<QualityAnomaly>
    >(
      "/anomalies/quality",
      { params, signal }
    );

    return response.data;
  },

  async demandSeries(
    params: AnomalyFilters,
    signal?: AbortSignal
  ) {

    const response = await api.get<DemandPoint[]>(
      "/anomalies/demand-series",
      { params, signal }
    );

    return response.data;
  },

  async dimensions(
    run_id: string,
    signal?: AbortSignal
  ) {

    const response =
      await api.get<AnomalyDimensions>(
        "/anomalies/dimensions",
        {
          params: { run_id },
          signal,
        }
      );

    return response.data;
  },
};