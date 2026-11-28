
import {
  useQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";

import {
  exceptionService,
  ExceptionApiError,
} from "../services/exception.service";

import {
  useExceptionAuthStore,
} from "../store/exceptionAuthStore";

import type {
  ExceptionFilters,
  ExceptionRunRequest,
  ExceptionTransitionRequest,
  ExceptionAssignmentRequest,
  ExceptionNoteRequest,
  PaginationRequest,
} from "../types/exceptions";

export const exceptionKeys = {
  all: ["exceptions"] as const,

  session: (epoch: number) =>
    ["exceptions", epoch] as const,

  status: (epoch: number) =>
    [...exceptionKeys.session(epoch), "status"] as const,

  summary: (epoch: number) =>
    [...exceptionKeys.session(epoch), "summary"] as const,

  cases: (
    epoch: number,
    filters: ExceptionFilters,
  ) =>
    [
      ...exceptionKeys.session(epoch),
      "cases",
      filters,
    ] as const,

  detail: (
    epoch: number,
    id: string,
  ) =>
    [
      ...exceptionKeys.session(epoch),
      "detail",
      id,
    ] as const,

  history: (
    epoch: number,
    id: string,
    pagination: PaginationRequest,
  ) =>
    [
      ...exceptionKeys.session(epoch),
      "history",
      id,
      pagination,
    ] as const,

  observations: (
    epoch: number,
    id: string,
    pagination: PaginationRequest,
  ) =>
    [
      ...exceptionKeys.session(epoch),
      "observations",
      id,
      pagination,
    ] as const,

  runs: (
    epoch: number,
    pagination: PaginationRequest,
  ) =>
    [
      ...exceptionKeys.session(epoch),
      "runs",
      pagination,
    ] as const,
};

function useAuthenticationContext() {
  const session = useExceptionAuthStore(
    (state) => state.session,
  );

  const epoch = useExceptionAuthStore(
    (state) => state.sessionEpoch,
  );

  return {
    enabled: session !== null,
    epoch,
  };
}

function retryRequest(
  failureCount: number,
  error: Error,
): boolean {
  if (
    error instanceof ExceptionApiError &&
    error.status !== null &&
    error.status >= 400 &&
    error.status < 500
  ) {
    return false;
  }

  return failureCount < 1;
}

export function useExceptionStatus() {
  const { enabled, epoch } =
    useAuthenticationContext();

  return useQuery({
    queryKey: exceptionKeys.status(epoch),

    queryFn: ({ signal }) =>
      exceptionService.status(signal),

    enabled,

    staleTime: 5_000,

    refetchInterval: 15_000,

    retry: retryRequest,
  });
}

export function useExceptionSummary() {
  const { enabled, epoch } =
    useAuthenticationContext();

  return useQuery({
    queryKey: exceptionKeys.summary(epoch),

    queryFn: ({ signal }) =>
      exceptionService.summary(signal),

    enabled,

    staleTime: 10_000,

    retry: retryRequest,
  });
}

export function useExceptionCases(
  filters: ExceptionFilters = {},
) {
  const { enabled, epoch } =
    useAuthenticationContext();

  return useQuery({
    queryKey: exceptionKeys.cases(
      epoch,
      filters,
    ),

    queryFn: ({ signal }) =>
      exceptionService.cases(filters, signal),

    enabled,

    staleTime: 10_000,

    retry: retryRequest,
  });
}

export function useExceptionDetail(
  id: string | null,
) {
  const { enabled, epoch } =
    useAuthenticationContext();

  return useQuery({
    queryKey: exceptionKeys.detail(
      epoch,
      id ?? "",
    ),

    queryFn: ({ signal }) =>
      exceptionService.detail(
        id ?? "",
        signal,
      ),

    enabled: enabled && Boolean(id),

    staleTime: 5_000,

    retry: retryRequest,
  });
}

export function useExceptionHistory(
  id: string | null,
  pagination: PaginationRequest = {},
) {
  const { enabled, epoch } =
    useAuthenticationContext();

  return useQuery({
    queryKey: exceptionKeys.history(
      epoch,
      id ?? "",
      pagination,
    ),

    queryFn: ({ signal }) =>
      exceptionService.history(
        id ?? "",
        pagination,
        signal,
      ),

    enabled: enabled && Boolean(id),

    staleTime: 5_000,

    retry: retryRequest,
  });
}

export function useExceptionObservations(
  id: string | null,
  pagination: PaginationRequest = {},
) {
  const { enabled, epoch } =
    useAuthenticationContext();

  return useQuery({
    queryKey: exceptionKeys.observations(
      epoch,
      id ?? "",
      pagination,
    ),

    queryFn: ({ signal }) =>
      exceptionService.observations(
        id ?? "",
        pagination,
        signal,
      ),

    enabled: enabled && Boolean(id),

    staleTime: 10_000,

    retry: retryRequest,
  });
}

export function useExceptionRuns(
  pagination: PaginationRequest = {},
) {
  const { enabled, epoch } =
    useAuthenticationContext();

  return useQuery({
    queryKey: exceptionKeys.runs(
      epoch,
      pagination,
    ),

    queryFn: ({ signal }) =>
      exceptionService.runs(
        pagination,
        signal,
      ),

    enabled,

    staleTime: 10_000,

    retry: retryRequest,
  });
}

function useWorkflowInvalidation() {
  const queryClient = useQueryClient();

  const epoch = useExceptionAuthStore(
    (state) => state.sessionEpoch,
  );

  return async () => {
    const state =
      useExceptionAuthStore.getState();

    if (
      state.session !== null &&
      state.sessionEpoch === epoch
    ) {
      await queryClient.invalidateQueries({
        queryKey: exceptionKeys.session(epoch),
      });
    }
  };
}

export function useRunExceptionCollection() {
  const invalidate = useWorkflowInvalidation();

  return useMutation({
    mutationFn: (request: ExceptionRunRequest) =>
      exceptionService.run(request),

    retry: false,

    onSuccess: invalidate,

    onError: invalidate,
  });
}

export function useTransitionException() {
  const invalidate = useWorkflowInvalidation();

  return useMutation({
    mutationFn: ({
      id,
      request,
    }: {
      id: string;
      request: ExceptionTransitionRequest;
    }) =>
      exceptionService.transition(
        id,
        request,
      ),

    retry: false,

    onSuccess: invalidate,

    onError: invalidate,
  });
}

export function useAssignException() {
  const invalidate = useWorkflowInvalidation();

  return useMutation({
    mutationFn: ({
      id,
      request,
    }: {
      id: string;
      request: ExceptionAssignmentRequest;
    }) =>
      exceptionService.assign(
        id,
        request,
      ),

    retry: false,

    onSuccess: invalidate,

    onError: invalidate,
  });
}

export function useAddExceptionNote() {
  const invalidate = useWorkflowInvalidation();

  return useMutation({
    mutationFn: ({
      id,
      request,
    }: {
      id: string;
      request: ExceptionNoteRequest;
    }) =>
      exceptionService.note(
        id,
        request,
      ),

    retry: false,

    onSuccess: invalidate,

    onError: invalidate,
  });
}

export function useVerifyExceptionRun() {
  return useMutation({
    mutationFn: (runId: string) =>
      exceptionService.verifyRun(runId),

    retry: false,
  });
}
