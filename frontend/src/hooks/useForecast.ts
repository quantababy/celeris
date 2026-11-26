
import {
  useQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";

import { forecastService } from "../services/forecast.service";

import type {
  ForecastFilters,
} from "../types/forecast";

export function useForecastReport() {
  return useQuery({
    queryKey: ["forecasts", "report"],

    queryFn: ({ signal }) =>
      forecastService.report(signal),

    retry: false,
    staleTime: 10000,
  });
}

export function useRunForecast() {
  const client = useQueryClient();

  return useMutation({
    mutationFn: (provisional: boolean) =>
      forecastService.run(provisional),

    onSuccess: (result) => {
      client.setQueryData(
        ["forecasts", "report"],
        result,
      );

      void client.invalidateQueries({
        queryKey: ["forecasts"],
      });
    },
  });
}

export function useForecastRecords(
  filters: ForecastFilters,
  enabled: boolean,
) {
  return useQuery({
    queryKey: [
      "forecasts",
      "records",
      filters,
    ],

    queryFn: ({ signal }) =>
      forecastService.records(
        filters,
        signal,
      ),

    enabled,
    retry: false,
  });
}

export function useForecastSeries(
  filters: ForecastFilters,
  enabled: boolean,
) {
  return useQuery({
    queryKey: [
      "forecasts",
      "series",
      filters,
    ],

    queryFn: ({ signal }) =>
      forecastService.series(
        filters,
        signal,
      ),

    enabled,
    retry: false,
  });
}

export function useForecastDimensions(
  runId: string,
  enabled: boolean,
) {
  return useQuery({
    queryKey: [
      "forecasts",
      "dimensions",
      runId,
    ],

    queryFn: ({ signal }) =>
      forecastService.dimensions(
        runId,
        signal,
      ),

    enabled,
    retry: false,
  });
}

export function useForecastMetrics(
  runId: string,
  enabled: boolean,
  level = "holdout",
) {
  return useQuery({
    queryKey: [
      "forecasts",
      "metrics",
      runId,
      level,
    ],

    queryFn: ({ signal }) =>
      forecastService.metrics(
        runId,
        level,
        signal,
      ),

    enabled,
    retry: false,
  });
}

export function useForecastHierarchy(
  runId: string,
  level: string,
  enabled: boolean,
) {
  return useQuery({
    queryKey: [
      "forecasts",
      "hierarchy",
      runId,
      level,
    ],

    queryFn: ({ signal }) =>
      forecastService.hierarchy(
        runId,
        level,
        signal,
      ),

    enabled,
    retry: false,
  });
}
