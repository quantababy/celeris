
import {
  useQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";

import { featureService } from
  "../services/feature.service";

export function useFeatureReport() {

  return useQuery({
    queryKey: ["features", "report"],

    queryFn: ({ signal }) =>
      featureService.report(signal),

    retry: false,
  });
}

export function useRunFeatures() {

  const client = useQueryClient();

  return useMutation({
    mutationFn: featureService.run,

    onSuccess: (result) => {

      client.setQueryData(
        ["features", "report"],
        result
      );

      void client.invalidateQueries({
        queryKey: ["features"],
      });
    },
  });
}

export function useFeatureRegistry(
  runId: string,
  enabled: boolean
) {

  return useQuery({
    queryKey: [
      "features",
      "registry",
      runId,
    ],

    queryFn: ({ signal }) =>
      featureService.registry(
        runId,
        signal
      ),

    enabled,
    retry: false,
  });
}

export function useDriverOrigins(
  runId: string,
  enabled: boolean
) {

  return useQuery({
    queryKey: [
      "features",
      "origins",
      runId,
    ],

    queryFn: ({ signal }) =>
      featureService.origins(
        runId,
        signal
      ),

    enabled,
    retry: false,
  });
}

export function useMacroDrivers(
  runId: string,
  origin: string,
  enabled: boolean
) {

  return useQuery({
    queryKey: [
      "features",
      "drivers",
      runId,
      origin,
    ],

    queryFn: ({ signal }) =>
      featureService.drivers(
        runId,
        origin || undefined,
        signal
      ),

    enabled,
    retry: false,
  });
}
