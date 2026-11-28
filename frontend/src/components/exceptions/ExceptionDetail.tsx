
import { useState } from "react";

import {
  FileSearch,
  LoaderCircle,
  AlertTriangle,
  ShieldCheck,
  Fingerprint,
  FileText,
} from "lucide-react";

import {
  useExceptionDetail,
} from "../../hooks/useExceptions";

import {
  SOURCE_LABELS,
  STATUS_LABELS,
  PRIORITY_LABELS,
  PRIORITY_STYLES,
  formatNumber,
  formatImpact,
  formatTimestamp,
  humanize,
} from "../../utils/exceptions";

import {
  errorMessage,
} from "../../utils/exceptions";

import ExceptionWorkflowActions from
  "./ExceptionWorkflowActions";

import ExceptionAuditTimeline from
  "./ExceptionAuditTimeline";

import ExceptionObservationHistory from
  "./ExceptionObservationHistory";

type DetailTab =
  | "overview"
  | "evidence"
  | "workflow"
  | "history";

interface Props {
  exceptionId: string | null;
  latestPublicationId: string | null;
}

const TABS: {
  value: DetailTab;
  label: string;
}[] = [
  { value: "overview", label: "Overview" },
  { value: "evidence", label: "Evidence" },
  { value: "workflow", label: "Workflow" },
  { value: "history", label: "History" },
];

export default function ExceptionDetail({
  exceptionId,
  latestPublicationId,
}: Props) {
  const [tab, setTab] =
    useState<DetailTab>("overview");

  const detail = useExceptionDetail(exceptionId);

  if (!exceptionId) {
    return (
      <section className="flex min-h-[420px] flex-col items-center justify-center rounded-xl border border-slate-800 bg-[#0e1625] p-6 text-center">
        <FileSearch className="h-10 w-10 text-slate-600" />

        <h2 className="mt-4 text-sm font-medium text-slate-300">
          Exception investigation
        </h2>

        <p className="mt-3 max-w-xs text-xs leading-5 text-slate-500">
          Select an exception from the queue to inspect
          its evidence, operational impact and planner
          workflow.
        </p>
      </section>
    );
  }

  if (detail.isPending) {
    return (
      <div className="flex min-h-64 items-center justify-center gap-3 rounded-xl border border-slate-800 bg-[#0e1625] text-sm text-slate-400">
        <LoaderCircle className="h-5 w-5 animate-spin text-teal-400" />

        Loading exception evidence
      </div>
    );
  }

  if (detail.error || !detail.data) {
    return (
      <section
        role="alert"
        className="rounded-xl border border-red-500/20 bg-[#0e1625] p-5"
      >
        <p className="flex items-center gap-3 text-sm text-red-300">
          <AlertTriangle className="h-5 w-5" />

          {detail.error
            ? errorMessage(detail.error)
            : "Exception details unavailable."}
        </p>

        <button
          type="button"
          onClick={() => void detail.refetch()}
          className="mt-4 rounded-lg border border-slate-700 px-4 py-2 text-xs text-slate-300"
        >
          Retry
        </button>
      </section>
    );
  }

  const { case: record, observation } = detail.data;

  const inLatestPublication =
    latestPublicationId !== null &&
    record.latest_run_id === latestPublicationId;

  const metadata = [
    {
      label: "Workflow status",
      value: STATUS_LABELS[record.status],
    },
    {
      label: "Assigned owner",
      value: record.owner ?? "Unassigned",
    },
    {
      label: "Evidence status",
      value: humanize(observation.evidence_status),
    },
    {
      label: "Case version",
      value: formatNumber(record.version, 0),
    },
    {
      label: "Observations",
      value: formatNumber(record.observation_count, 0),
    },
    {
      label: "Publication visibility",
      value: inLatestPublication
        ? "Latest publication"
        : "Historical only",
    },
  ];

  const scope = [
    {
      label: "SKU",
      value: observation.scope.sku,
    },
    {
      label: "Region",
      value: observation.scope.region,
    },
    {
      label: "Product family",
      value: observation.scope.family,
    },
    {
      label: "Period start",
      value: observation.scope.period_start,
    },
    {
      label: "Period end",
      value: observation.scope.period_end,
    },
    {
      label: "Entity reference",
      value: observation.scope.entity_reference,
    },
  ];

  return (
    <div className="min-w-0 space-y-4">
      <section className="rounded-xl border border-slate-800 bg-[#0e1625] p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2 text-xs text-teal-300">
            <FileSearch className="h-4 w-4" />

            {SOURCE_LABELS[record.source]}
          </div>

          <span className={`rounded-md border px-2 py-1 text-[10px] font-medium ${
            PRIORITY_STYLES[record.priority]
          }`}>
            {PRIORITY_LABELS[record.priority]}
          </span>
        </div>

        <h2 className="mt-4 break-words text-xl font-semibold text-white">
          {observation.title}
        </h2>

        <p className="mt-2 break-words text-xs text-slate-400">
          {record.sku ?? "Unspecified SKU"}
          {" · "}
          {record.region ?? "Unspecified region"}
        </p>

        {!inLatestPublication && (
          <p className="mt-4 rounded-lg border border-amber-500/20 bg-amber-500/5 p-3 text-xs leading-5 text-amber-300">
            This case was not represented in the latest
            publication. Its evidence is historical and
            must not be treated as a current condition
            without further review.
          </p>
        )}

        {Boolean(record.recurrence_pending) && (
          <p className="mt-4 rounded-lg border border-amber-500/20 bg-amber-500/5 p-3 text-xs text-amber-300">
            Recurrence review is pending.
          </p>
        )}

        <div
          role="group"
          aria-label="Exception investigation sections"
          className="mt-5 grid grid-cols-4 gap-1 rounded-lg border border-slate-800 bg-[#080e19] p-1"
        >
          {TABS.map((item) => (
            <button
              type="button"
              key={item.value}
              aria-pressed={tab === item.value}
              onClick={() => setTab(item.value)}
              className={`rounded-md px-1 py-2 text-[11px] font-medium transition ${
                tab === item.value
                  ? "bg-teal-500/15 text-teal-300"
                  : "text-slate-500 hover:text-slate-200"
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>

        {tab === "overview" && (
          <div className="mt-5 space-y-5">
            <p className="whitespace-pre-wrap break-words text-sm leading-6 text-slate-400">
              {observation.description}
            </p>

            <div className="grid grid-cols-2 gap-3">
              {metadata.map((item) => (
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
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Quantified operational impact
              </h3>

              {observation.impacts.length === 0 ? (
                <p className="mt-3 text-xs text-slate-500">
                  No quantified impact available.
                </p>
              ) : (
                <div className="mt-3 grid gap-3 sm:grid-cols-2">
                  {observation.impacts.map((impact) => (
                    <div
                      key={`${impact.metric}-${impact.unit}-${impact.currency}`}
                      className="rounded-lg border border-slate-800 bg-[#080e19] p-3"
                    >
                      <p className="text-xs text-slate-400">
                        {humanize(impact.metric)}
                      </p>

                      <p className="mt-2 break-words text-xl font-medium text-teal-300">
                        {formatImpact(impact)}
                      </p>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="rounded-lg border border-teal-500/20 bg-teal-500/5 p-4">
              <h3 className="text-xs font-semibold text-teal-300">
                Recommended planner review
              </h3>

              <p className="mt-2 whitespace-pre-wrap break-words text-sm leading-6 text-slate-400">
                {observation.recommended_review}
              </p>
            </div>

            <div className="space-y-2 border-t border-slate-800 pt-4 text-xs text-slate-500">
              <p>
                First observed:{" "}
                {formatTimestamp(record.first_seen_at)}
              </p>

              <p>
                Last observed:{" "}
                {formatTimestamp(record.last_seen_at)}
              </p>
            </div>
          </div>
        )}

        {tab === "evidence" && (
          <div className="mt-5 space-y-5">
            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Exception scope
              </h3>

              <div className="mt-3 grid grid-cols-2 gap-3">
                {scope.map((item) => (
                  <div
                    key={item.label}
                    className="min-w-0 rounded-lg bg-[#080e19] p-3"
                  >
                    <p className="text-[11px] text-slate-500">
                      {item.label}
                    </p>

                    <p className="mt-2 break-all text-xs leading-5 text-slate-300">
                      {item.value ?? "—"}
                    </p>
                  </div>
                ))}
              </div>
            </div>

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Analytical artifact references
              </h3>

              <div className="mt-3 max-h-[500px] space-y-3 overflow-y-auto pr-1">
                {observation.evidence.map((item, index) => (
                  <article
                    key={`${item.run_id}-${item.record_reference}-${index}`}
                    className="rounded-lg border border-slate-800 bg-[#080e19] p-4"
                  >
                    <div className="flex items-center justify-between gap-3">
                      <FileText className="h-4 w-4 text-teal-400" />

                      <span className="text-[10px] text-slate-400">
                        {humanize(item.status)}
                      </span>
                    </div>

                    <p className="mt-3 break-all font-mono text-xs leading-5 text-slate-200">
                      {item.artifact}
                    </p>

                    <div className="mt-4 space-y-3">
                      {[
                        {
                          label: "Source",
                          value: SOURCE_LABELS[item.source],
                        },
                        {
                          label: "Source run",
                          value: item.run_id,
                        },
                        {
                          label: "Record reference",
                          value: item.record_reference,
                        },
                      ].map((field) => (
                        <div key={field.label}>
                          <p className="text-[10px] text-slate-500">
                            {field.label}
                          </p>

                          <p className="mt-1 break-all text-xs text-slate-300">
                            {field.value}
                          </p>
                        </div>
                      ))}
                    </div>

                    <div className="mt-4 rounded-lg bg-slate-900 p-3">
                      <div className="flex items-center gap-2">
                        <Fingerprint className="h-4 w-4 text-teal-400" />

                        <p className="text-[11px] text-slate-400">
                          Artifact SHA-256
                        </p>
                      </div>

                      <p className="mt-2 break-all font-mono text-[10px] leading-5 text-slate-500">
                        {item.artifact_sha256}
                      </p>
                    </div>

                    {item.provisional && (
                      <p className="mt-3 text-[10px] text-amber-300">
                        Provisional evidence
                      </p>
                    )}
                  </article>
                ))}
              </div>
            </div>
          </div>
        )}

        {tab === "workflow" && (
          <p className="mt-5 text-xs leading-5 text-slate-500">
            Every planner action is validated against
            the persistent case version. The original
            analytical observation remains immutable.
          </p>
        )}

        {tab === "history" && (
          <p className="mt-5 text-xs leading-5 text-slate-500">
            Inspect human workflow decisions and
            historical analytical publications separately.
          </p>
        )}
      </section>

      {tab === "workflow" && (
        <ExceptionWorkflowActions
          key={record.exception_id}
          record={record}
          refreshing={detail.isFetching}
        />
      )}

      {tab === "history" && (
        <>
          <ExceptionAuditTimeline
            key={`audit-${record.exception_id}`}
            exceptionId={record.exception_id}
          />

          <ExceptionObservationHistory
            key={`observations-${record.exception_id}`}
            exceptionId={record.exception_id}
            latestRunId={record.latest_run_id}
          />
        </>
      )}

      <div className="flex items-start gap-2 px-1 text-xs leading-5 text-slate-500">
        <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-teal-400" />

        Analytical fingerprints provide stored evidence
        traceability. Upstream currentness is not
        independently verified.
      </div>
    </div>
  );
}
