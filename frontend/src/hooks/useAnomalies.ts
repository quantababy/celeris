import {
  useQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";

import { anomalyService } from
  "../services/anomaly.service";

import type { AnomalyFilters } from
  "../types/anomalies";

export function useAnomalyReport() {

  return useQuery({
    queryKey: ["anomalies", "report"],

    queryFn: ({ signal }) =>
      anomalyService.report(signal),

    retry: false,
  });
}

export function useRunAnomalies() {

  const client = useQueryClient();

  return useMutation({
    mutationFn: anomalyService.run,

    onSuccess: (data) => {

      client.setQueryData(
        ["anomalies", "report"],
        data
      );

      void client.invalidateQueries({
        queryKey: ["anomalies"],
      });
    },
  });
}

export function useAnomalyRegister(
  filters: AnomalyFilters,
  enabled: boolean
) {

  return useQuery({
    queryKey: [
      "anomalies",
      "register",
      filters,
    ],

    queryFn: ({ signal }) =>
      anomalyService.register(
        filters,
        signal
      ),

    enabled,
    retry: false,
  });
}

export function useDemandSeries(
  filters: AnomalyFilters,
  enabled: boolean
) {

  return useQuery({
    queryKey: [
      "anomalies",
      "series",
      filters,
    ],

    queryFn: ({ signal }) =>
      anomalyService.demandSeries(
        filters,
        signal
      ),

    enabled,
    retry: false,
  });
}

export function useAnomalyDimensions(
  runId: string,
  enabled: boolean
) {

  return useQuery({
    queryKey: [
      "anomalies",
      "dimensions",
      runId,
    ],

    queryFn: ({ signal }) =>
      anomalyService.dimensions(
        runId,
        signal
      ),

    enabled,
    retry: false,
  });
}

export function useQualityAnomalies(
  runId: string,
  offset: number,
  enabled: boolean
) {

  return useQuery({
    queryKey: [
      "anomalies",
      "quality",
      runId,
      offset,
    ],

    queryFn: ({ signal }) =>
      anomalyService.quality(
        {
          run_id: runId,
          limit: 50,
          offset,
        },
        signal
      ),

    enabled,
    retry: false,
  });
}