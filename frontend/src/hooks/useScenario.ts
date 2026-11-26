
import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { scenarioService } from "../services/scenario.service";

import type {
  ScenarioRequest,
} from "../types/scenario";

export function useScenarioBaseline() {
  return useQuery({
    queryKey: ["scenario", "baseline"],

    queryFn: ({ signal }) =>
      scenarioService.baseline(signal),

    retry: false,
    staleTime: 10000,
    refetchInterval: 15000,
  });
}

export function useRunScenario() {
  const client = useQueryClient();

  return useMutation({
    mutationFn: (request: ScenarioRequest) =>
      scenarioService.run(request),

    onSuccess: (result) => {
      client.setQueryData(
        [
          "scenario",
          "manifest",
          result.scenario_id,
        ],

        result,
      );
    },
  });
}

export function useScenarioReport<T>(
  scenarioId: string,
  report: string,
  limit = 100,
  offset = 0,
) {
  return useQuery({
    queryKey: [
      "scenario",
      "report",
      scenarioId,
      report,
      limit,
      offset,
    ],

    queryFn: ({ signal }) =>
      scenarioService.report<T>(
        scenarioId,
        report,
        signal,
        limit,
        offset,
      ),

    enabled: Boolean(scenarioId),

    retry: false,

    staleTime: 60000,
  });
}
