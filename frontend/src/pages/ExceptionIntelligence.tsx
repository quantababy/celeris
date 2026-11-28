
import { useState } from "react";

import {
  RefreshCw,
  ShieldCheck,
  AlertTriangle,
  LoaderCircle,
  FileSearch,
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

import {
  exceptionKeys,
  useExceptionStatus,
  useExceptionSummary,
  useExceptionDetail,
} from "../hooks/useExceptions";

import {
  useExceptionAuthStore,
} from "../store/exceptionAuthStore";

import {
  errorMessage,
  formatImpact,
  formatTimestamp,
  humanize,
  SOURCE_LABELS,
  STATUS_LABELS,
  PRIORITY_STYLES,
  PRIORITY_LABELS,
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

  const detail = useExceptionDetail(selectedId);

  const loading =
    status.isPending || summary.isPending;

  const refreshing =
    status.isFetching || summary.isFetching;

  const failure = status.error ?? summary.error;

  const data = summary.data;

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
          disabled={refreshing}
          onClick={() => {
            void queryClient.invalidateQueries({
              queryKey: exceptionKeys.session(epoch),
            });
          }}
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

          <ExceptionSummaryCards summary={data} />

          <ExceptionCollectionControls
            serverRunning={
              status.data.collection_running
            }
          />

          <ExceptionSourceCoverage summary={data} />

          <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
            <ExceptionQueue
              selectedId={selectedId}
              latestPublicationId={
                data.latest_publication_id
              }
              onSelect={setSelectedId}
            />

            <section className="min-w-0 rounded-xl border border-slate-800 bg-[#0e1625] p-5">
              <div className="flex items-center gap-3">
                <FileSearch className="h-5 w-5 text-teal-400" />

                <h2 className="text-sm font-semibold text-white">
                  Exception evidence
                </h2>
              </div>

              {!selectedId && (
                <div className="flex min-h-64 flex-col items-center justify-center px-4 text-center">
                  <FileSearch className="h-10 w-10 text-slate-600" />

                  <p className="mt-4 text-sm text-slate-400">
                    Select an exception to inspect
                    its analytical evidence.
                  </p>
                </div>
              )}

              {selectedId && detail.isPending && (
                <div className="flex min-h-48 items-center justify-center gap-2 text-sm text-slate-500">
                  <LoaderCircle className="h-5 w-5 animate-spin text-teal-400" />

                  Loading evidence
                </div>
              )}

              {selectedId && detail.error && (
                <p
                  role="alert"
                  className="mt-4 rounded-lg border border-red-500/20 p-4 text-xs text-red-300"
                >
                  {errorMessage(detail.error)}
                </p>
              )}

              {selectedId &&
                !detail.error &&
                detail.data && (
                  <div className="mt-5 space-y-5">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <p className="text-xs text-slate-400">
                        {SOURCE_LABELS[
                          detail.data.case.source
                        ]}
                      </p>

                      <span
                        className={`rounded-md border px-2 py-1 text-xs ${
                          PRIORITY_STYLES[
                            detail.data.case.priority
                          ]
                        }`}
                      >
                        {PRIORITY_LABELS[
                          detail.data.case.priority
                        ]}
                      </span>
                    </div>

                    <h3 className="break-words text-lg font-semibold text-white">
                      {detail.data.observation.title}
                    </h3>

                    <p className="break-words text-sm leading-6 text-slate-400">
                      {detail.data.observation.description}
                    </p>

                    <div className="grid grid-cols-2 gap-3">
                      {[
                        {
                          label: "Workflow status",
                          value: STATUS_LABELS[
                            detail.data.case.status
                          ],
                        },
                        {
                          label: "Evidence status",
                          value: humanize(
                            detail.data.observation
                              .evidence_status,
                          ),
                        },
                        {
                          label: "Assigned owner",
                          value:
                            detail.data.case.owner ??
                            "Unassigned",
                        },
                        {
                          label: "Case version",
                          value: detail.data.case.version,
                        },
                      ].map((item) => (
                        <div
                          key={item.label}
                          className="min-w-0 rounded-lg bg-[#080e19] p-3"
                        >
                          <p className="text-[11px] text-slate-500">
                            {item.label}
                          </p>

                          <p className="mt-2 break-words text-sm text-slate-200">
                            {item.value}
                          </p>
                        </div>
                      ))}
                    </div>

                    <div>
                      <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                        Quantified impact
                      </h4>

                      {detail.data.observation.impacts
                        .length === 0 ? (
                        <p className="mt-3 text-xs text-slate-500">
                          No quantified impact available.
                        </p>
                      ) : (
                        <div className="mt-3 grid gap-3 sm:grid-cols-2">
                          {detail.data.observation.impacts.map(
                            (impact) => (
                              <div
                                key={`${impact.metric}-${impact.unit}-${impact.currency}`}
                                className="rounded-lg border border-slate-800 p-3"
                              >
                                <p className="text-xs text-slate-400">
                                  {humanize(impact.metric)}
                                </p>

                                <p className="mt-2 break-words text-lg font-medium text-teal-300">
                                  {formatImpact(impact)}
                                </p>
                              </div>
                            ),
                          )}
                        </div>
                      )}
                    </div>

                    <div className="rounded-lg border border-teal-500/15 bg-teal-500/5 p-4">
                      <h4 className="text-xs font-semibold text-teal-300">
                        Recommended planner review
                      </h4>

                      <p className="mt-2 break-words text-sm leading-6 text-slate-400">
                        {detail.data.observation
                          .recommended_review}
                      </p>
                    </div>

                    <p className="text-xs text-slate-500">
                      Last observed:{" "}
                      {formatTimestamp(
                        detail.data.case.last_seen_at,
                      )}
                    </p>
                  </div>
                )}
            </section>
          </div>

          <footer className="border-t border-slate-800 pt-4 text-xs leading-5 text-slate-500">
            Published evidence is retained independently
            of planner decisions. Upstream currentness
            is not independently verified.
            No automatic inventory or forecast changes
            are performed.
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
