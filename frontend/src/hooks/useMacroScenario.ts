
import {
  useQuery,
  useMutation,
} from "@tanstack/react-query";

import {
  macroScenarioService,
} from "../services/macroScenario.service";

import type {
  MacroScenarioRequest,
} from "../types/macroScenario";

export function useMacroBaseline() {
  return useQuery({

    queryKey: [
      "macro-scenario",
      "baseline",
    ],

    queryFn: ({ signal }) =>
      macroScenarioService.baseline(
        signal,
      ),

    staleTime: 30000,

    retry: false,
  });
}

export function useRunMacroScenario() {
  return useMutation({

    mutationFn: (
      request: MacroScenarioRequest,
    ) =>
      macroScenarioService.run(
        request,
      ),
  });
}

export function useMacroScenarioReport<T>(
  id: string,
  report: string,
) {
  return useQuery({

    queryKey: [
      "macro-scenario",
      id,
      report,
    ],

    queryFn: ({ signal }) =>
      macroScenarioService.report<T>(
        id,
        report,
        signal,
      ),

    enabled: Boolean(id),

    retry: false,

    staleTime: 60000,
  });
}
