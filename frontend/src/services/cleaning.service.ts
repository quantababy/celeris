
import api from "./api";

import type {
  CleaningManifest,
} from "../types/cleaning";

export const cleaningService = {
  async getReport(
    signal?: AbortSignal
  ): Promise<CleaningManifest> {

    const response =
      await api.get<CleaningManifest>(
        "/cleaning/report",
        { signal }
      );

    return response.data;
  },

  async run(): Promise<CleaningManifest> {

    const response =
      await api.post<CleaningManifest>(
        "/cleaning/run",
        undefined,
        { timeout: 0 }
      );

    return response.data;
  },
};
