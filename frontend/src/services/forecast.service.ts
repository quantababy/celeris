
import api from "./api";

import type {
  ForecastManifest,
  ForecastFilters,
  ForecastPage,
  ForecastSeries,
  ForecastDimensions,
  ForecastMetric,
  HierarchyRecord,
} from "../types/forecast";

export const forecastService = {
  async report(signal?: AbortSignal) {
    const { data } = await api.get<ForecastManifest>(
      "/forecasts/report",
      { signal },
    );

    return data;
  },

  async run(allowProvisional = false) {
    const { data } = await api.post<ForecastManifest>(
      "/forecasts/run",
      null,
      {
        timeout: 0,

        params: {
          allow_provisional: allowProvisional,
        },
      },
    );

    return data;
  },

  async records(
    filters: ForecastFilters,
    signal?: AbortSignal,
  ) {
    const { data } = await api.get<ForecastPage>(
      "/forecasts/records",
      {
        params: filters,
        signal,
      },
    );

    return data;
  },

  async series(
    filters: ForecastFilters,
    signal?: AbortSignal,
  ) {
    const { data } = await api.get<ForecastSeries[]>(
      "/forecasts/series",
      {
        params: {
          run_id: filters.run_id,
          sku: filters.sku,
          region: filters.region,
          family: filters.family,
        },

        signal,
      },
    );

    return data;
  },

  async dimensions(
    runId: string,
    signal?: AbortSignal,
  ) {
    const { data } =
      await api.get<ForecastDimensions>(
        "/forecasts/dimensions",
        {
          params: {
            run_id: runId,
          },

          signal,
        },
      );

    return data;
  },

  async metrics(
    runId: string,
    level = "holdout",
    signal?: AbortSignal,
  ) {
    const { data } = await api.get<ForecastMetric[]>(
      "/forecasts/metrics",
      {
        params: {
          run_id: runId,
          level,
        },

        signal,
      },
    );

    return data;
  },

  async hierarchy(
    runId: string,
    level = "portfolio",
    signal?: AbortSignal,
  ) {
    const { data } = await api.get<HierarchyRecord[]>(
      "/forecasts/hierarchy",
      {
        params: {
          run_id: runId,
          level,
        },

        signal,
      },
    );

    return data;
  },
};
