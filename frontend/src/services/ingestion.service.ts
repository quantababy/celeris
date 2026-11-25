
import api from "./api";
import type {
  IngestionReport,
} from "../types/ingestion";

export const ingestionService = {
  async getReport(
    signal?: AbortSignal
  ): Promise<IngestionReport> {

    const response = await api.get<IngestionReport>(
      "/ingestion/report",
      { signal }
    );

    return response.data;
  },

  async run(): Promise<IngestionReport> {

    const response = await api.post<IngestionReport>(
      "/ingestion/run",
      undefined,
      { timeout: 0 }
    );

    return response.data;
  },
};
