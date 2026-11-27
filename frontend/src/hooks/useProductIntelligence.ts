
import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import {
  productIntelligenceService,
} from "../services/productIntelligence.service";

import type {
  ProductMode,
  ProductRunRequest,
  LifecycleReport,
  StockoutReport,
  ReportQuery,
} from "../types/productIntelligence";

const PREFIX = "product-intelligence";

export function useProductStatus() {
  return useQuery({
    queryKey: [PREFIX, "status"],

    queryFn: ({ signal }) =>
      productIntelligenceService.status(signal),

    retry: false,

    refetchInterval: 30000,

    staleTime: 10000,
  });
}

export function useRunProductIntelligence() {
  const client = useQueryClient();

  return useMutation({
    mutationFn: (
      request: ProductRunRequest,
    ) =>
      productIntelligenceService.run(request),

    onSuccess: (manifest) => {
      client.setQueryData(
        [
          PREFIX,
          "manifest",
          manifest.run_id,
        ],
        manifest,
      );

      void client.invalidateQueries({
        queryKey: [PREFIX, "status"],
      });
    },
  });
}

export function useProductManifest(
  runId: string,
) {
  return useQuery({
    queryKey: [
      PREFIX,
      "manifest",
      runId,
    ],

    queryFn: ({ signal }) =>
      productIntelligenceService.manifest(
        runId,
        signal,
      ),

    enabled: Boolean(runId),

    retry: false,

    staleTime: 60000,
  });
}

export function useProductSummary(
  runId: string,
  allowStale = false,
) {
  return useQuery({
    queryKey: [
      PREFIX,
      "summary",
      runId,
      allowStale,
    ],

    queryFn: ({ signal }) =>
      productIntelligenceService.summary(
        runId,
        allowStale,
        signal,
      ),

    enabled: Boolean(runId),

    retry: false,

    staleTime: 15000,

    refetchInterval: 30000,
  });
}

export function useProductDimensions(
  runId: string,
  allowStale = false,
) {
  return useQuery({
    queryKey: [
      PREFIX,
      "dimensions",
      runId,
      allowStale,
    ],

    queryFn: ({ signal }) =>
      productIntelligenceService.dimensions(
        runId,
        allowStale,
        signal,
      ),

    enabled: Boolean(runId),

    retry: false,

    staleTime: 15000,
  });
}

export function useProductReport(
  mode: ProductMode,
  report: LifecycleReport | StockoutReport,
  params: ReportQuery,
  enabled = true,
) {
  return useQuery({
    queryKey: [
      PREFIX,
      "report",
      mode,
      report,
      params,
    ],

    queryFn: ({ signal }) =>
      productIntelligenceService.report(
        mode,
        report,
        params,
        signal,
      ),

    enabled:
      Boolean(params.run_id) && enabled,

    retry: false,

    staleTime: 15000,
  });
}
