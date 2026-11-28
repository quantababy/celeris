
import axios from "axios";

import { useExceptionAuthStore } from
  "../store/exceptionAuthStore";

import type {
  ExceptionSession,
  ExceptionServiceStatus,
  ExceptionSummary,
  ExceptionCase,
  ExceptionCaseDetail,
  ExceptionFilters,
  ExceptionAuditEvent,
  ExceptionObservationRecord,
  ExceptionRun,
  ExceptionRunVerification,
  ExceptionRunRequest,
  ExceptionRunResult,
  ExceptionTransitionRequest,
  ExceptionAssignmentRequest,
  ExceptionNoteRequest,
  PaginationRequest,
  PaginatedResponse,
} from "../types/exceptions";

const client = axios.create({
  baseURL:
    `${import.meta.env.VITE_API_URL || "/api/v1"}/exceptions`,

  timeout: 30_000,

  headers: {
    Accept: "application/json",
  },
});

export class ExceptionApiError extends Error {
  readonly status: number | null;

  constructor(
    message: string,
    status: number | null,
  ) {
    super(message);

    this.name = "ExceptionApiError";

    this.status = status;
  }
}

function normalizeError(error: unknown): Error {
  if (axios.isCancel(error)) {
    return new ExceptionApiError(
      "Request cancelled",
      null,
    );
  }

  if (axios.isAxiosError(error)) {
    const status = error.response?.status ?? null;

    const detail: unknown =
      error.response?.data?.detail;

    if (typeof detail === "string") {
      return new ExceptionApiError(
        detail,
        status,
      );
    }

    if (status === 422) {
      return new ExceptionApiError(
        "Invalid request. Check the supplied values.",
        status,
      );
    }

    if (status === 503) {
      return new ExceptionApiError(
        "Exception service is unavailable.",
        status,
      );
    }

    if (status === null) {
      return new ExceptionApiError(
        "Unable to connect to the exception service.",
        status,
      );
    }

    return new ExceptionApiError(
      `Exception request failed (${status}).`,
      status,
    );
  }

  return new Error("Unexpected exception service error.");
}

function authorization(token: string) {
  return {
    Authorization: `Bearer ${token}`,
  };
}

async function authenticatedRequest<T>(
  operation: (token: string) => Promise<{ data: T }>,
): Promise<T> {
  const state = useExceptionAuthStore.getState();

  const token = state.token;

  const epoch = state.sessionEpoch;

  if (!token) {
    throw new ExceptionApiError(
      "Authentication required.",
      401,
    );
  }

  try {
    const response = await operation(token);

    const current =
      useExceptionAuthStore.getState();

    if (
      current.sessionEpoch !== epoch ||
      current.token !== token
    ) {
      throw new ExceptionApiError(
        "Authentication session changed.",
        null,
      );
    }

    return response.data;
  } catch (error) {
    if (
      axios.isAxiosError(error) &&
      error.response?.status === 401
    ) {
      const current =
        useExceptionAuthStore.getState();

      if (current.sessionEpoch === epoch) {
        current.lock();
      }
    }

    if (error instanceof ExceptionApiError) {
      throw error;
    }

    throw normalizeError(error);
  }
}

async function get<T>(
  path: string,
  params?: object,
  signal?: AbortSignal,
): Promise<T> {
  return authenticatedRequest((token) =>
    client.get<T>(path, {
      params,
      signal,
      headers: authorization(token),
    }),
  );
}

async function post<T>(
  path: string,
  body: object,
  timeout = 30_000,
): Promise<T> {
  return authenticatedRequest((token) =>
    client.post<T>(path, body, {
      timeout,
      headers: authorization(token),
    }),
  );
}

function identifier(value: string): string {
  return encodeURIComponent(value);
}

export const exceptionService = {
  async authenticate(
    token: string,
    signal?: AbortSignal,
  ): Promise<ExceptionSession> {
    try {
      const response =
        await client.get<ExceptionSession>(
          "/session",
          {
            signal,

            headers: authorization(
              token.trim(),
            ),
          },
        );

      return response.data;
    } catch (error) {
      throw normalizeError(error);
    }
  },

  status(signal?: AbortSignal) {
    return get<ExceptionServiceStatus>(
      "/status",
      undefined,
      signal,
    );
  },

  summary(signal?: AbortSignal) {
    return get<ExceptionSummary>(
      "/summary",
      undefined,
      signal,
    );
  },

  run(request: ExceptionRunRequest) {
    return post<ExceptionRunResult>(
      "/run",
      request,
      0,
    );
  },

  cases(
    filters: ExceptionFilters = {},
    signal?: AbortSignal,
  ) {
    return get<PaginatedResponse<ExceptionCase>>(
      "/cases",
      filters,
      signal,
    );
  },

  detail(
    exceptionId: string,
    signal?: AbortSignal,
  ) {
    return get<ExceptionCaseDetail>(
      `/cases/${identifier(exceptionId)}`,
      undefined,
      signal,
    );
  },

  history(
    exceptionId: string,
    pagination: PaginationRequest = {},
    signal?: AbortSignal,
  ) {
    return get<
      PaginatedResponse<ExceptionAuditEvent>
    >(
      `/cases/${identifier(exceptionId)}/history`,
      pagination,
      signal,
    );
  },

  observations(
    exceptionId: string,
    pagination: PaginationRequest = {},
    signal?: AbortSignal,
  ) {
    return get<
      PaginatedResponse<ExceptionObservationRecord>
    >(
      `/cases/${identifier(exceptionId)}/observations`,
      pagination,
      signal,
    );
  },

  transition(
    exceptionId: string,
    request: ExceptionTransitionRequest,
  ) {
    return post<ExceptionCase>(
      `/cases/${identifier(exceptionId)}/transition`,
      request,
    );
  },

  assign(
    exceptionId: string,
    request: ExceptionAssignmentRequest,
  ) {
    return post<ExceptionCase>(
      `/cases/${identifier(exceptionId)}/assign`,
      request,
    );
  },

  note(
    exceptionId: string,
    request: ExceptionNoteRequest,
  ) {
    return post<ExceptionCase>(
      `/cases/${identifier(exceptionId)}/notes`,
      request,
    );
  },

  runs(
    pagination: PaginationRequest = {},
    signal?: AbortSignal,
  ) {
    return get<PaginatedResponse<ExceptionRun>>(
      "/runs",
      pagination,
      signal,
    );
  },

  verifyRun(
    runId: string,
    signal?: AbortSignal,
  ) {
    return get<ExceptionRunVerification>(
      `/runs/${identifier(runId)}/verify`,
      undefined,
      signal,
    );
  },
};
