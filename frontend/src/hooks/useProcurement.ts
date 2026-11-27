
import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import {
  procurementService,
} from "../services/procurement.service";

import type {
  ProcurementPlanRequest,
  ProcurementPriority,
} from "../types/procurement";

export function useProcurementBaseline() {
  return useQuery({
    queryKey: ["procurement", "baseline"],

    queryFn: ({ signal }) =>
      procurementService.baseline(signal),

    retry: false,
    staleTime: 15000,
    refetchInterval: 30000,
  });
}

export function useRunProcurement() {
  const client = useQueryClient();

  return useMutation({
    mutationFn: (
      request: ProcurementPlanRequest,
    ) =>
      procurementService.run(request),

    onSuccess: (result) => {
      client.setQueryData(
        [
          "procurement",
          "manifest",
          result.plan_id,
        ],
        result,
      );
    },
  });
}

export function useLoadProcurement() {
  return useMutation({
    mutationFn: (id: string) =>
      procurementService.manifest(id),
  });
}

export function useProcurementReport<T>(
  planId: string,
  report: "recommendations" | "comparison",
  limit = 25,
  offset = 0,
  priority?: ProcurementPriority,
  enabled = true,
) {
  return useQuery({
    queryKey: [
      "procurement",
      planId,
      report,
      limit,
      offset,
      priority ?? "all",
    ],

    queryFn: ({ signal }) =>
      procurementService.report<T>(
        planId,
        report,
        signal,
        limit,
        offset,
        priority,
      ),

    enabled:
      Boolean(planId) && enabled,

    retry: false,
    staleTime: 60000,
  });
}

export function useAvailableScenarios(
  baselineRunId: string,
  enabled = true,
) {
  return useQuery({

    queryKey: [
      "procurement",
      "available-scenarios",
      baselineRunId,
    ],

    queryFn: ({ signal }) =>
      procurementService.scenarios(signal),

    enabled:
      enabled && Boolean(baselineRunId),

    retry: false,

    staleTime: 30000,
  });
}