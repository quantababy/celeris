
import {
  CheckCircle2,
  CircleMinus,
  AlertCircle,
  Database,
  ShieldAlert,
} from "lucide-react";

import type {
  ExceptionSource,
  ExceptionSummary,
} from "../../types/exceptions";

import {
  SOURCE_LABELS,
  formatNumber,
  humanize,
  shortIdentifier,
} from "../../utils/exceptions";

const SOURCES: ExceptionSource[] = [
  "data_quality",
  "demand_anomaly",
  "forecast",
  "procurement",
  "lifecycle",
  "stockout",
];

interface Props {
  summary: ExceptionSummary;
}

export default function ExceptionSourceCoverage({
  summary,
}: Props) {
  const coverage = summary.source_coverage;

  const collected = coverage?.filter(
    (item) => item.status === "collected",
  ).length ?? 0;

  return (
    <section className="rounded-xl border border-slate-800 bg-[#0e1625] p-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Database className="h-5 w-5 text-teal-400" />

          <div>
            <h2 className="text-sm font-semibold text-white">
              Analytical source coverage
            </h2>

            <p className="mt-1 text-xs text-slate-500">
              Availability in the latest publication
            </p>
          </div>
        </div>

        <span className="text-sm text-slate-300">
          {coverage
            ? `${collected} / ${SOURCES.length} collected`
            : "Not yet assessed"}
        </span>
      </div>

      <div className="mt-5 h-2 overflow-hidden rounded-full bg-slate-800">
        {coverage && (
          <div
            className="h-full rounded-full bg-teal-500 transition-all duration-700"
            style={{
              width: `${
                collected / SOURCES.length * 100
              }%`,
            }}
          />
        )}
      </div>

      <div className="mt-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
        {SOURCES.map((source) => {
          const item = coverage?.find(
            (row) => row.source === source,
          );

          const ready = item?.status === "collected";

          const unavailable =
            item?.status === "unavailable";

          const Icon = ready
            ? CheckCircle2
            : unavailable
              ? AlertCircle
              : CircleMinus;

          return (
            <div
              key={source}
              className="min-w-0 rounded-lg border border-slate-800 bg-[#080e19] p-4"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="text-xs font-medium text-slate-200">
                  {SOURCE_LABELS[source]}
                </span>

                <Icon
                  className={`h-4 w-4 shrink-0 ${
                    ready
                      ? "text-teal-400"
                      : unavailable
                        ? "text-amber-400"
                        : "text-slate-500"
                  }`}
                />
              </div>

              <p
                className={`mt-3 text-xs ${
                  ready
                    ? "text-teal-300"
                    : "text-slate-400"
                }`}
              >
                {item
                  ? humanize(item.status)
                  : "Awaiting publication"}
              </p>

              <div className="mt-4 grid grid-cols-2 gap-2">
                <div>
                  <p className="text-[10px] text-slate-500">
                    Source rows
                  </p>

                  <p className="mt-1 text-sm text-slate-200">
                    {formatNumber(item?.source_rows, 0)}
                  </p>
                </div>

                <div>
                  <p className="text-[10px] text-slate-500">
                    Signals
                  </p>

                  <p className="mt-1 text-sm text-slate-200">
                    {formatNumber(item?.emitted_signals, 0)}
                  </p>
                </div>
              </div>

              {item?.run_id && (
                <p
                  title={item.run_id}
                  className="mt-3 truncate font-mono text-[10px] text-slate-500"
                >
                  Run: {shortIdentifier(item.run_id)}
                </p>
              )}

              {item?.provisional && (
                <p className="mt-2 text-[10px] text-amber-300">
                  Provisional evidence
                </p>
              )}

              {item?.reason && (
                <p className="mt-3 break-words text-xs leading-5 text-slate-400">
                  {item.reason}
                </p>
              )}
            </div>
          );
        })}
      </div>

      {summary.coverage_gaps &&
        summary.coverage_gaps.length > 0 && (
          <div className="mt-5 rounded-lg border border-amber-500/20 bg-amber-500/5 p-4">
            <div className="flex items-center gap-2">
              <ShieldAlert className="h-4 w-4 text-amber-400" />

              <h3 className="text-sm font-medium text-amber-300">
                Coverage gaps
              </h3>
            </div>

            <div className="mt-3 space-y-2">
              {summary.coverage_gaps.map((gap, index) => (
                <p
                  key={`${gap.source}-${index}`}
                  className="break-words text-xs leading-5 text-slate-400"
                >
                  {gap.source
                    ? `${humanize(gap.source)}: `
                    : ""}
                  {gap.reason}
                </p>
              ))}
            </div>
          </div>
        )}

      <p className="mt-5 text-xs leading-5 text-slate-500">
        Collected status describes source availability
        at publication time, not verified currentness
        of upstream analytical artifacts.
      </p>
    </section>
  );
}
