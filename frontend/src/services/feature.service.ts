
import api from "./api";

import type {
  FeatureManifest,
  FeatureRegistry,
  DriverRelationship,
} from "../types/features";

export const featureService = {
  async run() {

    const response = await api.post<FeatureManifest>(
      "/features/run",
      undefined,
      { timeout: 0 }
    );

    return response.data;
  },

  async report(signal?: AbortSignal) {

    const response = await api.get<FeatureManifest>(
      "/features/report",
      { signal }
    );

    return response.data;
  },

  async registry(
    runId: string,
    signal?: AbortSignal
  ) {

    const response = await api.get<FeatureRegistry>(
      "/features/registry",
      {
        params: { run_id: runId },
        signal,
      }
    );

    return response.data;
  },

  async origins(
    runId: string,
    signal?: AbortSignal
  ) {

    const response = await api.get<string[]>(
      "/features/driver-origins",
      {
        params: { run_id: runId },
        signal,
      }
    );

    return response.data;
  },

  async drivers(
    runId: string,
    origin?: string,
    signal?: AbortSignal
  ) {

    const response = await api.get<DriverRelationship[]>(
      "/features/drivers",
      {
        params: {
          run_id: runId,
          origin,
        },
        signal,
      }
    );

    return response.data;
  },
};
