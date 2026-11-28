
import { useState } from "react";

import {
  Clock,
  CircleCheck,
  UserRound,
  MessageSquare,
  RefreshCw,
  AlertTriangle,
  Database,
  ArrowRight,
  ChevronLeft,
  ChevronRight,
  LoaderCircle,
} from "lucide-react";

import {
  useExceptionHistory,
} from "../../hooks/useExceptions";

import type {
  ExceptionEventType,
} from "../../types/exceptions";

import {
  STATUS_LABELS,
  formatTimestamp,
  formatNumber,
  errorMessage,
  shortIdentifier,
} from "../../utils/exceptions";

interface Props {
  exceptionId: string;
}

const PAGE_SIZE = 10;

const EVENT_META = {
  created: {
    label: "Exception created",
    Icon: Database,
    color: "text-teal-400",
  },

  observed: {
    label: "Analytical observation recorded",
    Icon: RefreshCw,
    color: "text-sky-400",
  },

  recurrence_detected: {
    label: "Recurrence review flagged",
    Icon: AlertTriangle,
    color: "text-amber-400",
  },

  status_changed: {
    label: "Workflow status changed",
    Icon: CircleCheck,
    color: "text-teal-400",
  },

  owner_changed: {
    label: "Planner assignment updated",
    Icon: UserRound,
    color: "text-violet-400",
  },

  note_added: {
    label: "Investigation note added",
    Icon: MessageSquare,
    color: "text-slate-300",
  },
} satisfies Record<
  ExceptionEventType,
  {
    label: string;
    Icon: typeof Clock;
    color: string;
  }
>;

function textValue(value: unknown): string | null {
  return typeof value === "string" && value.trim()
    ? value
    : null;
}

export default function ExceptionAuditTimeline({
  exceptionId,
}: Props) {
  const [offset, setOffset] = useState(0);

  const history = useExceptionHistory(
    exceptionId,
    {
      limit: PAGE_SIZE,
      offset,
    },
  );

  const total = history.data?.total ?? 0;

  return (
    <section className="rounded-xl border border-slate-800 bg-[#0e1625] p-5">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Clock className="h-5 w-5 text-teal-400" />

          <h3 className="text-sm font-semibold text-white">
            Audit timeline
          </h3>
        </div>

        <span className="text-xs text-slate-500">
          {history.data
            ? `${formatNumber(total, 0)} events`
            : "—"}
        </span>
      </div>

      <p className="mt-2 text-xs text-slate-500">
        Immutable workflow history · Newest first
      </p>

      {history.isPending && (
        <div className="flex items-center gap-2 py-8 text-xs text-slate-400">
          <LoaderCircle className="h-4 w-4 animate-spin text-teal-400" />

          Loading audit history
        </div>
      )}

      {history.error && (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-red-500/20 p-3 text-xs text-red-300"
        >
          {errorMessage(history.error)}
        </div>
      )}

      {!history.error && history.data && (
        <>
          {history.data.items.length === 0 && (
            <p className="py-8 text-center text-sm text-slate-500">
              No audit events on this page.
            </p>
          )}

          <div className="mt-5 max-h-[540px] space-y-4 overflow-y-auto pr-1">
            {history.data.items.map((event) => {
              const meta = EVENT_META[event.event_type] ?? {
                label: event.event_type,
                Icon: Clock,
                color: "text-slate-400",
              };

              const note = textValue(
                event.details.note,
              );

              return (
                <article
                  key={event.event_id}
                  className="relative flex gap-3 rounded-lg border border-slate-800 bg-[#080e19] p-3"
                >
                  <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-800/70">
                    <meta.Icon
                      className={`h-4 w-4 ${meta.color}`}
                    />
                  </div>

                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <h4 className="text-xs font-medium text-slate-200">
                        {meta.label}
                      </h4>

                      <span className="font-mono text-[10px] text-slate-500">
                        v{event.case_version}
                      </span>
                    </div>

                    <p className="mt-2 break-words text-[11px] text-slate-400">
                      {event.actor}
                    </p>

                    <p className="mt-1 text-[10px] text-slate-500">
                      {formatTimestamp(event.created_at)}
                    </p>

                    {event.previous_status &&
                      event.new_status && (
                        <div className="mt-3 flex flex-wrap items-center gap-2 text-xs text-slate-300">
                          {STATUS_LABELS[
                            event.previous_status
                          ]}

                          <ArrowRight className="h-3 w-3 text-slate-500" />

                          {STATUS_LABELS[
                            event.new_status
                          ]}
                        </div>
                      )}

                    {event.event_type === "owner_changed" && (
                      <p className="mt-3 break-words text-xs text-slate-300">
                        {textValue(
                          event.details.previous_owner,
                        ) ?? "Unassigned"}
                        {" → "}
                        {textValue(
                          event.details.new_owner,
                        ) ?? "Unassigned"}
                      </p>
                    )}

                    {note && (
                      <p className="mt-3 whitespace-pre-wrap break-words rounded-md bg-slate-900 p-3 text-xs leading-5 text-slate-400">
                        {note}
                      </p>
                    )}

                    {event.run_id && (
                      <p
                        title={event.run_id}
                        className="mt-3 truncate font-mono text-[10px] text-slate-500"
                      >
                        Run: {shortIdentifier(event.run_id)}
                      </p>
                    )}
                  </div>
                </article>
              );
            })}
          </div>

          <div className="mt-5 flex items-center justify-between border-t border-slate-800 pt-4">
            <span className="text-xs text-slate-500">
              Page {Math.floor(offset / PAGE_SIZE) + 1}
            </span>

            <div className="flex gap-2">
              <button
                type="button"
                aria-label="Previous audit page"
                disabled={offset === 0 || history.isFetching}
                onClick={() =>
                  setOffset((value) =>
                    Math.max(0, value - PAGE_SIZE),
                  )
                }
                className="rounded-lg border border-slate-700 p-2 text-slate-400 hover:bg-slate-800 disabled:opacity-30"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>

              <button
                type="button"
                aria-label="Next audit page"
                disabled={
                  offset + PAGE_SIZE >= total ||
                  history.isFetching
                }
                onClick={() =>
                  setOffset((value) => value + PAGE_SIZE)
                }
                className="rounded-lg border border-slate-700 p-2 text-slate-400 hover:bg-slate-800 disabled:opacity-30"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
