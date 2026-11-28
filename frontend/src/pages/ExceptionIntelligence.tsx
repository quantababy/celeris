
import { useState } from "react";

import {
  RefreshCw,
  ShieldCheck,
  AlertTriangle,
  LoaderCircle,
} from "lucide-react";

import {
  useQueryClient,
} from "@tanstack/react-query";

import ExceptionAuthGate from
  "../components/exceptions/ExceptionAuthGate";

import ExceptionSummaryCards from
  "../components/exceptions/ExceptionSummaryCards";

import ExceptionSourceCoverage from
  "../components/exceptions/ExceptionSourceCoverage";

import ExceptionCollectionControls from
  "../components/exceptions/ExceptionCollectionControls";

import ExceptionQueue from
  "../components/exceptions/ExceptionQueue";

import ExceptionDetail from
  "../components/exceptions/ExceptionDetail";

import ExceptionPublicationHistory from
  "../components/exceptions/ExceptionPublicationHistory";

import {
  exceptionKeys,
  useExceptionStatus,
  useExceptionSummary,
} from "../hooks/useExceptions";

import {
  useExceptionAuthStore,
} from "../store/exceptionAuthStore";

import {
  errorMessage,
} from "../utils/exceptions";

function ExceptionWorkspace() {
  const queryClient = useQueryClient();

  const epoch = useExceptionAuthStore(
    (state) => state.sessionEpoch,
  );

  const [selectedId, setSelectedId] =
    useState<string | null>(null);

  const status = useExceptionStatus();

  const summary = useExceptionSummary();

  const loading =
    status.isPending ||
    summary.isPending;

  const refreshing =
    status.isFetching ||
    summary.isFetching;

  const failure =
    status.error ??
    summary.error;

  const data = summary.data;

  function refresh() {
    void queryClient.invalidateQueries({
      queryKey: exceptionKeys.session(epoch),
    });
  }

  return (
    <div className="min-w-0 space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-[10px] font-semibold uppercase tracking-[0.25em] text-teal-400">
            Planning operations
          </p>

          <h1 className="mt-2 text-2xl font-semibold text-white">
            Exception Action Center
          </h1>

          <p className="mt-2 text-sm text-slate-400">
            Evidence-driven investigation and
            persistent planner decisions.
          </p>
        </div>

        <button
          type="button"
          onClick={refresh}
          disabled={refreshing}
          className="flex items-center gap-2 rounded-lg border border-slate-700 px-4 py-2.5 text-sm text-slate-300 hover:bg-slate-800 disabled:opacity-40"
        >
          <RefreshCw
            className={`h-4 w-4 ${
              refreshing ? "animate-spin" : ""
            }`}
          />

          Refresh
        </button>
      </header>

      {loading && (
        <div className="flex items-center gap-3 rounded-xl border border-slate-800 bg-[#0e1625] p-6 text-sm text-slate-400">
          <LoaderCircle className="h-5 w-5 animate-spin text-teal-400" />

          Loading protected workspace
        </div>
      )}

      {failure && (
        <div
          role="alert"
          className="flex items-start gap-3 rounded-xl border border-red-500/20 bg-red-500/5 p-4 text-sm text-red-300"
        >
          <AlertTriangle className="h-5 w-5 shrink-0" />

          {errorMessage(failure)}
        </div>
      )}

      {!failure && data && status.data && (
        <>
          <div className="flex flex-wrap items-center gap-3 rounded-lg border border-slate-800 bg-[#0e1625] px-4 py-3">
            <ShieldCheck className="h-4 w-4 text-teal-400" />

            <span className="text-xs text-teal-300">
              Authenticated workspace
            </span>

            <span className="text-xs text-slate-500">
              ·
            </span>

            <span className="text-xs text-slate-400">
              Storage:{" "}
              {status.data.workflow_storage_available
                ? "Available"
                : "Unavailable"}
            </span>

            <span className="text-xs text-slate-500">
              ·
            </span>

            <span className="text-xs text-amber-300">
              {data.production_ready
                ? "Production ready"
                : "Development / provisional"}
            </span>

            <span className="ml-auto text-xs text-slate-500">
              Automatic actions:{" "}
              {data.automatic_actions
                ? "Enabled"
                : "Disabled"}
            </span>
          </div>

          <ExceptionSummaryCards
            summary={data}
          />

          <ExceptionCollectionControls
            serverRunning={
              status.data.collection_running
            }
          />

          <ExceptionSourceCoverage
            summary={data}
          />

                    <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)]">
            <ExceptionQueue
              selectedId={selectedId}
              latestPublicationId={
                data.latest_publication_id
              }
              onSelect={setSelectedId}
            />

            <ExceptionDetail
              key={selectedId ?? "no-selection"}
              exceptionId={selectedId}
              latestPublicationId={
                data.latest_publication_id
              }
            />
          </div>

          <ExceptionPublicationHistory
            latestPublicationId={
              data.latest_publication_id
            }
          />

          <footer className="border-t border-slate-800 pt-4 text-xs leading-5 text-slate-500">
            Published analytical evidence is retained
            independently of planner decisions.
            Upstream currentness is not independently
            verified. No automatic inventory or forecast
            changes are performed.
          </footer>
        </>
      )}
    </div>
  );
}

export default function ExceptionIntelligence() {
  return (
    <ExceptionAuthGate>
      <ExceptionWorkspace />
    </ExceptionAuthGate>
  );
}
