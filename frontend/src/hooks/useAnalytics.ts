
import { useQuery } from "@tanstack/react-query";

import { analyticsService } from "../services/analytics.service";

import type {
  AnalyticsFilters,
} from "../types/analytics";

const defaults = {
  retry: false,
  staleTime: 30000,
};

export function usePipelineStatus() {
  return useQuery({
    ...defaults,

    queryKey: ["analytics", "status"],

    queryFn: ({ signal }) =>
      analyticsService.status(signal),

    refetchInterval: 15000,
  });
}

export function useAnalyticsDimensions(
  runId: string,
  enabled: boolean,
) {
  return useQuery({
    ...defaults,

    queryKey: [
      "analytics",
      "dimensions",
      runId,
    ],

    queryFn: ({ signal }) =>
      analyticsService.dimensions(
        runId,
        signal,
      ),

    enabled,
  });
}

export function useAnalytics(
  filters: AnalyticsFilters,
  enabled: boolean,
) {
  const summary = useQuery({
    ...defaults,

    queryKey: [
      "analytics",
      "summary",
      filters,
    ],

    queryFn: ({ signal }) =>
      analyticsService.summary(
        filters,
        signal,
      ),

    enabled,
  });

  const monthly = useQuery({
    ...defaults,

    queryKey: [
      "analytics",
      "monthly",
      filters,
    ],

    queryFn: ({ signal }) =>
      analyticsService.monthly(
        filters,
        signal,
      ),

    enabled,
  });

  const families = useQuery({
    ...defaults,

    queryKey: [
      "analytics",
      "families",
      filters,
    ],

    queryFn: ({ signal }) =>
      analyticsService.contributions(
        "Product_Family",
        filters,
        signal,
      ),

    enabled,
  });

  const regions = useQuery({
    ...defaults,

    queryKey: [
      "analytics",
      "regions",
      filters,
    ],

    queryFn: ({ signal }) =>
      analyticsService.contributions(
        "Region",
        filters,
        signal,
      ),

    enabled,
  });

  const seasonality = useQuery({
    ...defaults,

    queryKey: [
      "analytics",
      "seasonality",
      filters,
    ],

    queryFn: ({ signal }) =>
      analyticsService.seasonality(
        filters,
        signal,
      ),

    enabled,
  });

  const growth = useQuery({
    ...defaults,

    queryKey: [
      "analytics",
      "growth",
      filters,
    ],

    queryFn: ({ signal }) =>
      analyticsService.growth(
        filters,
        signal,
      ),

    enabled,
  });

  const outlook = useQuery({
    ...defaults,

    queryKey: [
      "analytics",
      "outlook",
      filters,
    ],

    queryFn: ({ signal }) =>
      analyticsService.outlook(
        filters,
        signal,
      ),

    enabled,
  });

  return {
    summary,
    monthly,
    families,
    regions,
    seasonality,
    growth,
    outlook,
  };
}
