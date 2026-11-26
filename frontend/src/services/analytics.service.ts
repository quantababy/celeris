
import api from "./api";

import type {
  AnalyticsFilters,
  AnalyticsDimensions,
  AnalyticsResponse,
  PipelineStatus,
  DemandSummary,
  DemandMonth,
  Contribution,
  SeasonalityRecord,
  GrowthRecord,
  Outlook,
} from "../types/analytics";

async function get<T>(
  endpoint: string,
  params: object = {},
  signal?: AbortSignal,
): Promise<T> {
  const { data } = await api.get<T>(
    `/analytics/${endpoint}`,
    {
      params,
      signal,
    },
  );

  return data;
}

export const analyticsService = {
  status(signal?: AbortSignal) {
    return get<PipelineStatus>(
      "status",
      {},
      signal,
    );
  },

  dimensions(
    runId: string,
    signal?: AbortSignal,
  ) {
    return get<AnalyticsDimensions>(
      "dimensions",
      { run_id: runId },
      signal,
    );
  },

  summary(
    filters: AnalyticsFilters,
    signal?: AbortSignal,
  ) {
    return get<DemandSummary>(
      "summary",
      filters,
      signal,
    );
  },

  monthly(
    filters: AnalyticsFilters,
    signal?: AbortSignal,
  ) {
    return get<AnalyticsResponse<DemandMonth>>(
      "monthly",
      filters,
      signal,
    );
  },

  contributions(
    dimension: string,
    filters: AnalyticsFilters,
    signal?: AbortSignal,
  ) {
    return get<AnalyticsResponse<Contribution>>(
      "contributions",
      {
        ...filters,
        dimension,
        limit: 15,
      },
      signal,
    );
  },

  seasonality(
    filters: AnalyticsFilters,
    signal?: AbortSignal,
  ) {
    return get<
      AnalyticsResponse<SeasonalityRecord>
    >(
      "seasonality",
      filters,
      signal,
    );
  },

  growth(
    filters: AnalyticsFilters,
    signal?: AbortSignal,
  ) {
    return get<AnalyticsResponse<GrowthRecord>>(
      "growth",
      filters,
      signal,
    );
  },

  outlook(
    filters: AnalyticsFilters,
    signal?: AbortSignal,
  ) {
    return get<Outlook>(
      "outlook",
      {
        run_id: filters.run_id,
        sku: filters.sku,
        region: filters.region,
        family: filters.family,
      },
      signal,
    );
  },
};
