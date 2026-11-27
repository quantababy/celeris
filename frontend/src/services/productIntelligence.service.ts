
import api from "./api";

import type {
  ProductMode,
  ProductStatus,
  ProductManifest,
  ProductRunRequest,
  SummaryResponse,
  ProductDimensions,
  ProductReportResponse,
  ReportQuery,
  LifecycleReport,
  StockoutReport,
} from "../types/productIntelligence";

export const productIntelligenceService = {
  async status(signal?: AbortSignal) {
    const { data } = await api.get<ProductStatus>(
      "/lifecycle/status",
      { signal },
    );

    return data;
  },

  async run(request: ProductRunRequest) {
    const { data } = await api.post<ProductManifest>(
      "/lifecycle/run",
      request,
      { timeout: 0 },
    );

    return data;
  },

  async manifest(
    runId: string,
    signal?: AbortSignal,
  ) {
    const { data } = await api.get<ProductManifest>(
      "/lifecycle/manifest",
      {
        signal,
        params: { run_id: runId },
      },
    );

    return data;
  },

  async summary(
    runId: string,
    allowStale: boolean,
    signal?: AbortSignal,
  ) {
    const { data } = await api.get<SummaryResponse>(
      "/lifecycle/summary",
      {
        signal,

        params: {
          run_id: runId,
          allow_stale: allowStale,
        },
      },
    );

    return data;
  },

  async dimensions(
    runId: string,
    allowStale: boolean,
    signal?: AbortSignal,
  ) {
    const { data } =
      await api.get<ProductDimensions>(
        "/lifecycle/dimensions",
        {
          signal,

          params: {
            run_id: runId,
            allow_stale: allowStale,
          },
        },
      );

    return data;
  },

  async report(
    mode: ProductMode,
    report: LifecycleReport | StockoutReport,
    params: ReportQuery,
    signal?: AbortSignal,
  ) {
    const { data } =
      await api.get<ProductReportResponse>(
        `/${mode}/${report}`,
        {
          signal,
          params,
        },
      );

    return data;
  },
};
