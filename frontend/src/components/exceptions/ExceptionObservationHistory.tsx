
import { useState } from "react";

import {
  History,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  LoaderCircle,
  Fingerprint,
} from "lucide-react";

import {
  useExceptionObservations,
} from "../../hooks/useExceptions";

import {
  formatTimestamp,
  formatImpact,
  humanize,
  shortIdentifier,
  errorMessage,
  formatNumber,
} from "../../utils/exceptions";

interface Props {
  exceptionId: string;
  latestRunId: string;
}

const PAGE_SIZE = 10;

export default function ExceptionObservationHistory({
  exceptionId,
  latestRunId,
}: Props) {
  const [offset, setOffset] = useState(0);

  const [expanded, setExpanded] =
    useState<string | null>(null);

  const observations = useExceptionObservations(
    exceptionId,
    {
      limit: PAGE_SIZE,
      offset,
    },
  );

  const total = observations.data?.total ?? 0;

  return (
    <section className="rounded-xl border border-slate-800 bg-[#0e1625] p-5">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <History className="h-5 w-5 text-teal-400" />

          <h3 className="text-sm font-semibold text-white">
            Analytical observations
          </h3>
        </div>

        <span className="text-xs text-slate-500">
          {observations.data
            ? `${formatNumber(total, 0)} snapshots`
            : "—"}
        </span>
      </div>

      <p className="mt-2 text-xs leading-5 text-slate-500">
        Historical evidence is retained independently
        of planner decisions.
      </p>

      {observations.isPending && (
        <div className="flex items-center gap-2 py-8 text-xs text-slate-400">
          <LoaderCircle className="h-4 w-4 animate-spin text-teal-400" />

          Loading observations
        </div>
      )}

      {observations.error && (
        <p
          role="alert"
          className="mt-4 rounded-lg border border-red-500/20 p-3 text-xs text-red-300"
        >
          {errorMessage(observations.error)}
        </p>
      )}

      {!observations.error && observations.data && (
        <>
          {observations.data.items.length === 0 && (
            <p className="py-8 text-center text-xs text-slate-500">
              No observations on this page.
            </p>
          )}

          <div className="mt-5 max-h-[540px] space-y-3 overflow-y-auto pr-1">
            {observations.data.items.map((item) => {
              const active = expanded === item.run_id;

              const latest = item.run_id === latestRunId;

              const evidence = item.observation;

              return (
                <article
                  key={item.run_id}
                  className="overflow-hidden rounded-lg border border-slate-800 bg-[#080e19]"
                >
                  <button
                    type="button"
                    aria-expanded={active}
                    onClick={() =>
                      setExpanded(
                        active ? null : item.run_id,
                      )
                    }
                    className="flex w-full items-center justify-between gap-3 p-4 text-left"
                  >
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-mono text-xs text-slate-200">
                          {shortIdentifier(item.run_id)}
                        </span>

                        {latest && (
                          <span className="rounded bg-teal-500/10 px-2 py-1 text-[10px] text-teal-300">
                            Latest case observation
                          </span>
                        )}
                      </div>

                      <p className="mt-2 text-[11px] text-slate-500">
                        {formatTimestamp(item.observed_at)}
                      </p>
                    </div>

                    <ChevronDown
                      className={`h-4 w-4 shrink-0 text-slate-500 transition-transform ${
                        active ? "rotate-180" : ""
                      }`}
                    />
                  </button>

                  {active && (
                    <div className="space-y-4 border-t border-slate-800 p-4">
                      <div className="flex flex-wrap justify-between gap-3">
                        <h4 className="break-words text-sm font-medium text-white">
                          {evidence.title}
                        </h4>

                        <span className="text-xs text-amber-300">
                          {humanize(evidence.evidence_status)}
                        </span>
                      </div>

                      <p className="whitespace-pre-wrap break-words text-xs leading-6 text-slate-400">
                        {evidence.description}
                      </p>

                      {evidence.impacts.length > 0 ? (
                        <div className="grid gap-2 sm:grid-cols-2">
                          {evidence.impacts.map((impact) => (
                            <div
                              key={`${impact.metric}-${impact.unit}-${impact.currency}`}
                              className="rounded-lg border border-slate-800 p-3"
                            >
                              <p className="text-[11px] text-slate-500">
                                {humanize(impact.metric)}
                              </p>

                              <p className="mt-2 break-words text-sm text-teal-300">
                                {formatImpact(impact)}
                              </p>
                            </div>
                          ))}
                        </div>
                      ) : (
                        <p className="text-xs text-slate-500">
                          No quantified impact recorded.
                        </p>
                      )}

                      <div className="rounded-lg border border-slate-800 p-3">
                        <p className="text-xs text-slate-400">
                          Recorded priority:{" "}
                          {humanize(evidence.priority)}
                        </p>

                        <p className="mt-2 text-xs text-slate-400">
                          Evidence references:{" "}
                          {evidence.evidence.length}
                        </p>
                      </div>

                      <div className="rounded-lg bg-slate-900 p-3">
                        <div className="flex items-center gap-2">
                          <Fingerprint className="h-4 w-4 text-teal-400" />

                          <p className="text-xs text-slate-300">
                            Stored observation SHA-256
                          </p>
                        </div>

                        <p className="mt-2 break-all font-mono text-[10px] leading-5 text-slate-500">
                          {item.evidence_sha256}
                        </p>
                      </div>
                    </div>
                  )}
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
                aria-label="Previous observation page"
                disabled={
                  offset === 0 ||
                  observations.isFetching
                }
                onClick={() => {
                  setExpanded(null);

                  setOffset((value) =>
                    Math.max(0, value - PAGE_SIZE),
                  );
                }}
                className="rounded-lg border border-slate-700 p-2 text-slate-400 hover:bg-slate-800 disabled:opacity-30"
              >
                <ChevronLeft className="h-4 w-4" />
              </button>

              <button
                type="button"
                aria-label="Next observation page"
                disabled={
                  offset + PAGE_SIZE >= total ||
                  observations.isFetching
                }
                onClick={() => {
                  setExpanded(null);

                  setOffset((value) =>
                    value + PAGE_SIZE,
                  );
                }}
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
