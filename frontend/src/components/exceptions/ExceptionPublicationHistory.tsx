
import { useState } from "react";

import {
  History,
  Fingerprint,
  ShieldCheck,
  AlertTriangle,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  LoaderCircle,
  Database,
  Inbox,
  Copy,
  CheckCircle2,
} from "lucide-react";

import {
  useExceptionRuns,
  useVerifyExceptionRun,
} from "../../hooks/useExceptions";

import type {
  ExceptionRun,
} from "../../types/exceptions";

import {
  SOURCE_LABELS,
  formatNumber,
  formatTimestamp,
  humanize,
  shortIdentifier,
  errorMessage,
} from "../../utils/exceptions";

interface Props {
  latestPublicationId: string | null;
}

const PAGE_SIZE = 10;

function FingerprintField({
  label,
  value,
}: {
  label: string;
  value: string;
}) {
  const [message, setMessage] =
    useState<string | null>(null);

  async function copyFingerprint() {
    try {
      await navigator.clipboard.writeText(value);

      setMessage("Copied");
    } catch {
      setMessage("Copy unavailable");
    }
  }

  return (
    <div className="min-w-0 rounded-lg border border-slate-800 bg-[#080e19] p-3">
      <div className="flex items-center justify-between gap-3">
        <div className="flex min-w-0 items-center gap-2">
          <Fingerprint className="h-4 w-4 shrink-0 text-teal-400" />

          <p className="text-xs text-slate-400">
            {label}
          </p>
        </div>

        <button
          type="button"
          aria-label={`Copy ${label}`}
          onClick={() => void copyFingerprint()}
          className="shrink-0 rounded-md border border-slate-700 p-2 text-slate-400 hover:bg-slate-800"
        >
          {message === "Copied" ? (
            <CheckCircle2 className="h-3.5 w-3.5 text-teal-400" />
          ) : (
            <Copy className="h-3.5 w-3.5" />
          )}
        </button>
      </div>

      <p className="mt-3 break-all font-mono text-[11px] leading-5 text-slate-300">
        {value}
      </p>

      {message && (
        <p
          role="status"
          className="mt-2 text-[10px] text-slate-500"
        >
          {message}
        </p>
      )}
    </div>
  );
}

function PublicationVerification({
  run,
}: {
  run: ExceptionRun;
}) {
  const verification = useVerifyExceptionRun();

  const result = verification.data;

  const verified =
    result?.integrity_verified === true &&
    result.run_id === run.run_id &&
    result.payload_sha256 === run.payload_sha256;

  return (
    <section className="rounded-lg border border-slate-800 bg-[#080e19] p-4">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <ShieldCheck className="h-4 w-4 text-teal-400" />

          <h4 className="text-sm font-medium text-white">
            Evidence integrity
          </h4>
        </div>

        {verified && (
          <span className="text-xs text-teal-300">
            Verified
          </span>
        )}
      </div>

      <p className="mt-2 text-xs leading-5 text-slate-500">
        Recalculate the stored observation and
        collection fingerprints through the backend.
      </p>

      <button
        type="button"
        disabled={verification.isPending}
        onClick={() =>
          verification.mutate(run.run_id)
        }
        className="mt-4 flex w-full items-center justify-center gap-2 rounded-lg border border-teal-500/30 bg-teal-500/5 px-4 py-2.5 text-xs font-medium text-teal-300 transition hover:bg-teal-500/10 disabled:cursor-not-allowed disabled:opacity-40"
      >
        {verification.isPending ? (
          <LoaderCircle className="h-4 w-4 animate-spin" />
        ) : (
          <Fingerprint className="h-4 w-4" />
        )}

        {verification.isPending
          ? "Verifying stored evidence"
          : "Verify stored integrity"}
      </button>

      {verification.error && (
        <div
          role="alert"
          className="mt-4 flex items-start gap-3 rounded-lg border border-red-500/20 bg-red-500/5 p-3"
        >
          <AlertTriangle className="h-4 w-4 shrink-0 text-red-400" />

          <div>
            <p className="text-xs font-medium text-red-300">
              Integrity verification unsuccessful
            </p>

            <p className="mt-2 text-xs leading-5 text-slate-400">
              {errorMessage(verification.error)}
            </p>
          </div>
        </div>
      )}

      {!verification.error && result && (
        <div
          role="status"
          className={`mt-4 rounded-lg border p-4 ${
            verified
              ? "border-teal-500/20 bg-teal-500/5"
              : "border-red-500/20 bg-red-500/5"
          }`}
        >
          <div className="flex items-center gap-2">
            {verified ? (
              <CheckCircle2 className="h-4 w-4 text-teal-400" />
            ) : (
              <AlertTriangle className="h-4 w-4 text-red-400" />
            )}

            <p className={`text-xs font-medium ${
              verified
                ? "text-teal-300"
                : "text-red-300"
            }`}>
              {verified
                ? "Stored collection integrity verified"
                : "Verification result does not match this publication"}
            </p>
          </div>

          {verified && (
            <>
              <div className="mt-4 grid grid-cols-2 gap-3">
                <div>
                  <p className="text-[10px] text-slate-500">
                    Observations verified
                  </p>

                  <p className="mt-2 text-xl font-semibold text-white">
                    {formatNumber(
                      result.observations_verified,
                      0,
                    )}
                  </p>
                </div>

                <div>
                  <p className="text-[10px] text-slate-500">
                    Upstream currentness
                  </p>

                  <p className="mt-2 text-xs text-slate-300">
                    {result.upstream_currentness_verified
                      ? "Verified"
                      : "Not independently verified"}
                  </p>
                </div>
              </div>

              <p className="mt-4 text-xs leading-5 text-slate-500">
                This result verifies the persisted
                collection contents. It does not
                establish current business conditions
                or authorize automatic actions.
              </p>
            </>
          )}
        </div>
      )}
    </section>
  );
}

function PublicationCard({
  run,
  latest,
}: {
  run: ExceptionRun;
  latest: boolean;
}) {
  const [expanded, setExpanded] =
    useState(false);

  const coverage = run.source_coverage;

  const collected = coverage?.filter(
    (item) => item.status === "collected",
  ).length;

  const sourceTotal = coverage?.length;

  const complete =
    run.summary?.complete_source_availability;

  const coveragePercent =
    collected !== undefined &&
    sourceTotal !== undefined &&
    sourceTotal > 0
      ? collected / sourceTotal * 100
      : 0;

  const coverageLabel =
    complete === true
      ? "Complete collection"
      : complete === false
        ? "Partial collection"
        : "Coverage unassessed";

  return (
    <article className="min-w-0 overflow-hidden rounded-xl border border-slate-800 bg-[#0e1625]">
      <button
        type="button"
        aria-expanded={expanded}
        onClick={() =>
          setExpanded((value) => !value)
        }
        className="w-full p-5 text-left transition hover:bg-slate-800/20"
      >
        <div className="flex items-start justify-between gap-3">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <Database className="h-4 w-4 text-teal-400" />

              <p className="font-mono text-xs text-slate-200">
                {shortIdentifier(run.run_id, 16)}
              </p>

              {latest && (
                <span className="rounded-md bg-teal-500/10 px-2 py-1 text-[10px] text-teal-300">
                  Latest
                </span>
              )}
            </div>

            <p className="mt-2 text-xs text-slate-500">
              {formatTimestamp(run.created_at)}
            </p>
          </div>

          <ChevronDown
            className={`h-4 w-4 shrink-0 text-slate-500 transition-transform ${
              expanded ? "rotate-180" : ""
            }`}
          />
        </div>

        <div className="mt-5 grid grid-cols-3 gap-3">
          <div>
            <p className="text-[10px] text-slate-500">
              Sources collected
            </p>

            <p className="mt-2 text-lg font-semibold text-white">
              {coverage
                ? `${collected}/${sourceTotal}`
                : "—"}
            </p>
          </div>

          <div>
            <p className="text-[10px] text-slate-500">
              Observations
            </p>

            <p className="mt-2 text-lg font-semibold text-white">
              {formatNumber(
                run.summary?.unique_exceptions,
                0,
              )}
            </p>
          </div>

          <div>
            <p className="text-[10px] text-slate-500">
              Exception groups
            </p>

            <p className="mt-2 text-lg font-semibold text-white">
              {formatNumber(
                run.summary?.exception_groups,
                0,
              )}
            </p>
          </div>
        </div>

        <div className="mt-5 h-2 overflow-hidden rounded-full bg-slate-800">
          <div
            className="h-full rounded-full bg-teal-500 transition-all duration-700"
            style={{
              width: `${coveragePercent}%`,
            }}
          />
        </div>

        <p className={`mt-3 text-xs ${
          complete === true
            ? "text-teal-300"
            : complete === false
              ? "text-amber-300"
              : "text-slate-500"
        }`}>
          {coverageLabel}
        </p>
      </button>

      {expanded && (
        <div className="space-y-5 border-t border-slate-800 p-5">
          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Publication metadata
            </h4>

            <div className="mt-3 space-y-3">
              {[
                {
                  label: "Publication ID",
                  value: run.run_id,
                },
                {
                  label: "Created at",
                  value: formatTimestamp(
                    run.created_at,
                  ),
                },
                {
                  label: "Collection started",
                  value: formatTimestamp(
                    run.publication
                      ?.collection_started_at,
                  ),
                },
                {
                  label: "Collection finished",
                  value: formatTimestamp(
                    run.publication
                      ?.collection_finished_at,
                  ),
                },
                {
                  label: "Schema version",
                  value:
                    run.publication?.schema_version ??
                    "—",
                },
              ].map((item) => (
                <div
                  key={item.label}
                  className="grid grid-cols-[110px_minmax(0,1fr)] gap-3 border-b border-slate-800 pb-3 text-xs"
                >
                  <span className="text-slate-500">
                    {item.label}
                  </span>

                  <span className="break-all text-slate-300">
                    {item.value}
                  </span>
                </div>
              ))}
            </div>
          </div>

          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
              Source coverage
            </h4>

            {coverage ? (
              <div className="mt-3 space-y-2">
                {coverage.map((item) => (
                  <div
                    key={item.source}
                    className="rounded-lg border border-slate-800 bg-[#080e19] p-3"
                  >
                    <div className="flex items-center justify-between gap-3">
                      <span className="text-xs text-slate-300">
                        {SOURCE_LABELS[item.source]}
                      </span>

                      <span className={`text-[10px] ${
                        item.status === "collected"
                          ? "text-teal-300"
                          : "text-amber-300"
                      }`}>
                        {humanize(item.status)}
                      </span>
                    </div>

                    <div className="mt-3 grid grid-cols-2 gap-3">
                      <div>
                        <p className="text-[10px] text-slate-500">
                          Rows
                        </p>

                        <p className="mt-1 text-xs text-slate-300">
                          {formatNumber(
                            item.source_rows,
                            0,
                          )}
                        </p>
                      </div>

                      <div>
                        <p className="text-[10px] text-slate-500">
                          Emitted signals
                        </p>

                        <p className="mt-1 text-xs text-slate-300">
                          {formatNumber(
                            item.emitted_signals,
                            0,
                          )}
                        </p>
                      </div>
                    </div>

                    {item.reason && (
                      <p className="mt-3 break-words text-xs leading-5 text-slate-500">
                        {item.reason}
                      </p>
                    )}

                    {item.provisional && (
                      <p className="mt-2 text-[10px] text-amber-300">
                        Provisional evidence
                      </p>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <p className="mt-3 text-xs text-slate-500">
                Source coverage unavailable.
              </p>
            )}
          </div>

          <FingerprintField
            key={run.payload_sha256}
            label="Stored payload SHA-256"
            value={run.payload_sha256}
          />

          {run.publication && (
            <FingerprintField
              key={run.publication.content_sha256}
              label="Analytical content SHA-256"
              value={run.publication.content_sha256}
            />
          )}

          <PublicationVerification run={run} />
        </div>
      )}
    </article>
  );
}

export default function ExceptionPublicationHistory({
  latestPublicationId,
}: Props) {
  const [offset, setOffset] =
    useState(0);

  const runs = useExceptionRuns({
    limit: PAGE_SIZE,
    offset,
  });

  const total = runs.data?.total ?? 0;

  return (
    <section className="min-w-0 rounded-xl border border-slate-800 bg-[#0e1625] p-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <History className="h-5 w-5 text-teal-400" />

          <div>
            <h2 className="text-sm font-semibold text-white">
              Publication history
            </h2>

            <p className="mt-1 text-xs text-slate-500">
              Stored analytical collections · Newest first
            </p>
          </div>
        </div>

        <span className="text-xs text-slate-400">
          {runs.data
            ? `${formatNumber(total, 0)} collections`
            : "—"}
        </span>
      </div>

      {runs.isPending && (
        <div className="flex min-h-48 items-center justify-center gap-3 text-sm text-slate-500">
          <LoaderCircle className="h-5 w-5 animate-spin text-teal-400" />

          Loading publication history
        </div>
      )}

      {runs.error && (
        <div
          role="alert"
          className="mt-5 rounded-lg border border-red-500/20 bg-red-500/5 p-4"
        >
          <p className="text-xs text-red-300">
            {errorMessage(runs.error)}
          </p>

          <button
            type="button"
            onClick={() => void runs.refetch()}
            className="mt-3 rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300"
          >
            Retry
          </button>
        </div>
      )}

      {!runs.error && runs.data && (
        <>
          {runs.data.items.length === 0 && (
            <div className="flex min-h-56 flex-col items-center justify-center px-4 text-center">
              <Inbox className="h-10 w-10 text-slate-600" />

              <h3 className="mt-4 text-sm font-medium text-slate-300">
                {total === 0
                  ? "No publications available"
                  : "No publications on this page"}
              </h3>

              <p className="mt-2 max-w-sm text-xs leading-5 text-slate-500">
                {total === 0
                  ? "Successful analytical collections will appear here with their source coverage and integrity fingerprints."
                  : "Return to a previous page to inspect stored collections."}
              </p>
            </div>
          )}

          {runs.data.items.length > 0 && (
            <div className="mt-5 grid items-start gap-4 xl:grid-cols-2">
              {runs.data.items.map((run) => (
                <PublicationCard
                  key={run.run_id}
                  run={run}
                  latest={
                    run.run_id === latestPublicationId
                  }
                />
              ))}
            </div>
          )}

          {total > 0 && (
            <div className="mt-5 flex items-center justify-between gap-3 border-t border-slate-800 pt-4">
              <span className="text-xs text-slate-500">
                Page {Math.floor(offset / PAGE_SIZE) + 1}
                {" of "}
                {Math.ceil(total / PAGE_SIZE)}
              </span>

              <div className="flex gap-2">
                <button
                  type="button"
                  aria-label="Previous publication page"
                  disabled={
                    offset === 0 ||
                    runs.isFetching
                  }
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
                  aria-label="Next publication page"
                  disabled={
                    offset + PAGE_SIZE >= total ||
                    runs.isFetching
                  }
                  onClick={() =>
                    setOffset((value) =>
                      value + PAGE_SIZE,
                    )
                  }
                  className="rounded-lg border border-slate-700 p-2 text-slate-400 hover:bg-slate-800 disabled:opacity-30"
                >
                  <ChevronRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          )}
        </>
      )}

      <p className="mt-4 border-t border-slate-800 pt-4 text-xs leading-5 text-slate-500">
        Publication history is an immutable analytical
        inventory. Verifying a stored publication does
        not validate the current upstream datasets or
        establish production readiness.
      </p>
    </section>
  );
}
