
import api from "./api";
import type { HealthResponse } from "../types/system";

export const systemService = {
  async getHealth(
    signal?: AbortSignal
  ): Promise<HealthResponse> {
    const response = await api.get<HealthResponse>(
      "/health",
      { signal }
    );

    return response.data;
  },
};
