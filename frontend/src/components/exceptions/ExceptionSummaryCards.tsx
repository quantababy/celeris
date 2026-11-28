
import {
  Activity,
  AlertTriangle,
  Database,
  CheckCircle2,
  History,
  RefreshCw,
} from "lucide-react";

import type {
  ExceptionSummary,
} from "../../types/exceptions";

import {
  formatNumber,
} from "../../utils/exceptions";

interface Props {
  summary: ExceptionSummary;
}

export default function ExceptionSummaryCards({
  summary,
}: Props) {
  const available = summary.publication_available;

  const cards = [
    {
      label: "Persistent cases",
      value: summary.total_cases,
      Icon: Database,
      color: "text-slate-100",
    },
    {
      label: "Active cases",
      value: summary.active_cases,
      Icon: Activity,
      color: "text-amber-300",
    },
    {
      label: "Critical / High",
      value:
        summary.active_critical +
        summary.active_high,
      Icon: AlertTriangle,
      color: "text-red-400",
    },
    {
      label: "Resolved",
      value: summary.status_counts.resolved,
      Icon: CheckCircle2,
      color: "text-teal-400",
    },
    {
      label: "Historical only",
      value: summary.historical_only_cases,
      Icon: History,
      color: "text-slate-300",
    },
    {
      label: "Recurrence review",
      value: summary.recurrence_pending,
      Icon: RefreshCw,
      color: "text-violet-300",
    },
  ];

  const distribution = [
    {
      label: "Open",
      value: summary.status_counts.open,
      color: "bg-sky-400",
    },
    {
      label: "Acknowledged",
      value: summary.status_counts.acknowledged,
      color: "bg-violet-400",
    },
    {
      label: "Investigating",
      value: summary.status_counts.investigating,
      color: "bg-amber-400",
    },
    {
      label: "Resolved",
      value: summary.status_counts.resolved,
      color: "bg-teal-400",
    },
  ];

  return (
    <div className="space-y-5">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3 2xl:grid-cols-6">
        {cards.map((item) => (
          <div
            key={item.label}
            className="
              min-w-0 rounded-xl
              border border-slate-800
              bg-[#0e1625] p-5
              transition hover:border-slate-700
            "
          >
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs text-slate-400">
                {item.label}
              </span>

              <item.Icon
                className={`h-4 w-4 shrink-0 ${item.color}`}
              />
            </div>

            <div
              className={`mt-5 text-3xl font-semibold tabular-nums ${item.color}`}
            >
              {available
                ? formatNumber(item.value, 0)
                : "—"}
            </div>

            <p className="mt-2 text-[11px] text-slate-500">
              {available
                ? "Persistent workflow"
                : "Awaiting publication"}
            </p>
          </div>
        ))}
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <section className="rounded-xl border border-slate-800 bg-[#0e1625] p-5">
          <h2 className="text-sm font-semibold text-white">
            Workflow distribution
          </h2>

          <p className="mt-1 text-xs text-slate-500">
            Persistent case status
          </p>

          <div className="mt-6 space-y-5">
            {distribution.map((item) => {
              const percent =
                available && summary.total_cases > 0
                  ? item.value /
                    summary.total_cases * 100
                  : 0;

              return (
                <div key={item.label}>
                  <div className="mb-2 flex justify-between text-xs">
                    <span className="text-slate-400">
                      {item.label}
                    </span>

                    <span className="tabular-nums text-slate-200">
                      {available
                        ? formatNumber(item.value, 0)
                        : "—"}
                    </span>
                  </div>

                  <div className="h-2 overflow-hidden rounded-full bg-slate-800">
                    <div
                      className={`h-full rounded-full transition-all duration-700 ${item.color}`}
                      style={{ width: `${percent}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </section>

        <section className="rounded-xl border border-slate-800 bg-[#0e1625] p-5">
          <h2 className="text-sm font-semibold text-white">
            Publication visibility
          </h2>

          <p className="mt-1 text-xs text-slate-500">
            Latest publication versus historical inventory
          </p>

          {available ? (
            <>
              <div className="mt-6 grid grid-cols-2 gap-4">
                <div className="rounded-lg bg-[#080e19] p-4">
                  <p className="text-xs text-slate-400">
                    Latest publication
                  </p>

                  <p className="mt-2 text-2xl font-semibold text-teal-400">
                    {formatNumber(
                      summary.latest_publication_cases,
                      0,
                    )}
                  </p>
                </div>

                <div className="rounded-lg bg-[#080e19] p-4">
                  <p className="text-xs text-slate-400">
                    Historical only
                  </p>

                  <p className="mt-2 text-2xl font-semibold text-slate-300">
                    {formatNumber(
                      summary.historical_only_cases,
                      0,
                    )}
                  </p>
                </div>
              </div>

              <div className="mt-5 flex h-3 overflow-hidden rounded-full bg-slate-800">
                {summary.total_cases > 0 && (
                  <>
                    <div
                      className="bg-teal-500 transition-all duration-700"
                      style={{
                        width: `${
                          summary.latest_publication_cases /
                          summary.total_cases * 100
                        }%`,
                      }}
                    />

                    <div
                      className="bg-slate-500 transition-all duration-700"
                      style={{
                        width: `${
                          summary.historical_only_cases /
                          summary.total_cases * 100
                        }%`,
                      }}
                    />
                  </>
                )}
              </div>
            </>
          ) : (
            <div className="mt-6 rounded-lg border border-dashed border-slate-800 p-8 text-center text-sm text-slate-500">
              No analytical publication available.
            </div>
          )}

          <p className="mt-5 text-xs leading-5 text-slate-500">
            Historical-only cases remain available.
            Absence from the latest publication does
            not imply resolution.
          </p>
        </section>
      </div>
    </div>
  );
}
