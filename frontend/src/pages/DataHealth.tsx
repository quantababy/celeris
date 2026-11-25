
import { useState } from "react";

import {
  Database,
  ShieldCheck,
  AlertTriangle,
  Copy,
  Play,
  LoaderCircle,
  FileSearch,
  ChevronDown,
} from "lucide-react";

import MetricCard from "../components/ui/MetricCard";
import EmptyState from "../components/ui/EmptyState";
import StatusBadge from "../components/ui/StatusBadge";
import CleaningPanel from "../components/ui/CleaningPanel";

import {
  useIngestionReport,
  useRunIngestion,
} from "../hooks/useIngestion";

const number = new Intl.NumberFormat("en-US");

export default function DataHealth() {

  const report = useIngestionReport();
  const run = useRunIngestion();

  const [expanded, setExpanded] =
    useState<string | null>(null);

  const data = report.data;

  const summary = data?.summary;

  return (
    <div className="space-y-6">

      <div className="flex flex-wrap items-center justify-between gap-4">

        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-teal-400">
            Workstream 01
          </p>

          <h1 className="mt-2 text-3xl font-semibold text-white">
            Data Health
          </h1>

          <p className="mt-2 text-sm text-slate-400">
            Source inventory, structural validation
            and data-quality intelligence.
          </p>
        </div>

        <button
          onClick={() => run.mutate()}
          disabled={run.isPending}
          className="flex items-center gap-2 rounded-xl bg-teal-400 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-teal-300 disabled:opacity-50"
        >
          {run.isPending ? (
            <LoaderCircle
              size={17}
              className="animate-spin"
            />
          ) : (
            <Play size={17} />
          )}

          {run.isPending
            ? "Profiling datasets..."
            : "Run ingestion"}
        </button>

      </div>

      {run.isError && (
        <div
          role="alert"
          className="rounded-xl border border-red-500/20 bg-red-500/5 p-4 text-sm text-red-400"
        >
          {run.error.message}
        </div>
      )}

      {report.isError && !data && (
        <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-4 text-sm text-amber-400">
          No report could be loaded.
          Run ingestion to generate one.
          If the error persists, check the backend.
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 2xl:grid-cols-4">

        <MetricCard
          title="Profiled datasets"
          value={
            data
              ? `${summary?.profiled_files ?? 0} / ${data.expected_files}`
              : "—"
          }
          description="Successfully inspected CSV files"
          icon={Database}
        />

        <MetricCard
          title="Records inspected"
          value={
            summary
              ? number.format(summary.total_rows)
              : "—"
          }
          description="Rows across profiled datasets"
          icon={FileSearch}
        />

        <MetricCard
          title="Missing cells"
          value={
            summary
              ? number.format(
                  summary.total_missing_cells
                )
              : "—"
          }
          description="Potential missing-value markers"
          icon={AlertTriangle}
        />

        <MetricCard
          title="Exact duplicates"
          value={
            summary
              ? number.format(
                  summary.total_exact_duplicates
                )
              : "—"
          }
          description="Repeated complete records"
          icon={Copy}
        />

      </div>

      {data && (
        <section className="panel space-y-4 p-5">

          <div className="flex flex-wrap items-center justify-between gap-3">

            <div className="flex items-center gap-3">
              <ShieldCheck
                size={21}
                className="text-teal-400"
              />

              <h2 className="font-semibold">
                Latest ingestion run
              </h2>
            </div>

            <StatusBadge
              status={
                data.status === "structurally_valid"
                  ? "success"
                  : data.status === "validation_failed"
                    ? "error"
                    : "warning"
              }
              label={data.status.replaceAll("_", " ")}
            />

          </div>

          <div className="grid gap-4 text-sm sm:grid-cols-3">

            <div>
              <p className="text-xs text-slate-500">
                Run identifier
              </p>

              <p className="mt-1 font-mono text-xs">
                {data.run_id.slice(0, 12)}
              </p>
            </div>

            <div>
              <p className="text-xs text-slate-500">
                Duration
              </p>

              <p className="mt-1">
                {data.duration_seconds.toFixed(3)} s
              </p>
            </div>

            <div>
              <p className="text-xs text-slate-500">
                Last completed
              </p>

              <p className="mt-1">
                {new Date(
                  data.finished_at
                ).toLocaleString()}
              </p>
            </div>

          </div>

          {data.missing_required_files.length > 0 && (
            <div className="rounded-xl border border-amber-500/20 bg-amber-500/5 p-4">

              <p className="text-sm font-medium text-amber-400">
                Missing registered datasets
              </p>

              <div className="mt-3 flex flex-wrap gap-2">

                {data.missing_required_files.map(
                  (file) => (
                    <span
                      key={file}
                      className="rounded-md bg-amber-500/10 px-3 py-1 text-xs text-amber-300"
                    >
                      {file}
                    </span>
                  )
                )}

              </div>
            </div>
          )}

        </section>
      )}

      {data?.failures.map((failure) => (
        <section
          key={failure.filename}
          className="rounded-xl border border-red-500/20 p-4"
        >
          <p className="font-medium text-red-400">
            {failure.filename}
          </p>

          <p className="mt-2 text-sm text-slate-400">
            {failure.error_type}: {failure.message}
          </p>
        </section>
      ))}

      <section className="panel p-5">

        <h2 className="mb-5 font-semibold">
          Dataset quality inventory
        </h2>

        {!data?.datasets.length ? (

          <EmptyState
            title="No profiled datasets available"
            description="Place the original CSV files in backend/data/raw and select Run ingestion."
          />

        ) : (

          <div className="space-y-4">

            {data.datasets.map((dataset) => {

              const p = dataset.profile;

              const isExpanded =
                expanded === p.filename;

              return (
                <article
                  key={p.filename}
                  className="overflow-hidden rounded-xl border border-slate-800"
                >

                  <button
                    aria-expanded={isExpanded}
                    onClick={() =>
                      setExpanded(
                        isExpanded ? null : p.filename
                      )
                    }
                    className="flex w-full flex-wrap items-center gap-4 bg-slate-900/40 p-4 text-left"
                  >

                    <Database
                      size={23}
                      className="text-teal-400"
                    />

                    <div className="min-w-0 flex-1">

                      <p className="font-medium">
                        {p.filename}
                      </p>

                      <p className="mt-1 text-xs text-slate-500">
                        {number.format(p.rows)} rows
                        {" · "}
                        {p.columns} columns
                        {" · "}
                        {dataset.encoding}
                      </p>

                    </div>

                    <StatusBadge
                      status={
                        !dataset.validation.structurally_valid
                          ? "error"
                          : !dataset.registered
                            ? "warning"
                            : "success"
                      }
                      label={
                        !dataset.validation.structurally_valid
                          ? "Invalid structure"
                          : !dataset.registered
                            ? "Unregistered"
                            : "Structural checks passed"
                      }
                    />

                    <ChevronDown
                      size={17}
                      className={`text-slate-500 transition-transform ${
                        isExpanded ? "rotate-180" : ""
                      }`}
                    />

                  </button>

                  {isExpanded && (
                    <div className="space-y-4 p-4">

                      <div className="grid gap-3 text-sm sm:grid-cols-3">

                        <div>
                          <p className="text-xs text-slate-500">
                            Missing cells
                          </p>

                          <p className="mt-1">
                            {number.format(p.missing_cells)}
                          </p>
                        </div>

                        <div>
                          <p className="text-xs text-slate-500">
                            Exact duplicates
                          </p>

                          <p className="mt-1">
                            {number.format(
                              p.exact_duplicate_rows
                            )}
                          </p>
                        </div>

                        <div>
                          <p className="text-xs text-slate-500">
                            Duplicate business keys
                          </p>

                          <p className="mt-1">
                            {p.duplicate_key_rows ?? "N/A"}
                          </p>
                        </div>

                      </div>

                      <p className="break-all font-mono text-[11px] text-slate-500">
                        SHA-256: {dataset.fingerprint.sha256}
                      </p>

                      {(dataset.validation.errors.length > 0 ||
                        dataset.validation.warnings.length > 0) && (
                        <div className="space-y-2">
                          {[
                            ...dataset.validation.errors,
                            ...dataset.validation.warnings,
                          ].map((issue, index) => (
                            <div
                              key={index}
                              className="rounded-lg bg-slate-900 p-3 text-xs text-slate-400"
                            >
                              {String(issue.code ?? "ISSUE")}
                              {" — "}
                              {String(issue.message ?? "")}
                              {typeof issue.count === "number"
                                ? ` (${issue.count} rows)`
                                : ""}
                              {Array.isArray(issue.columns)
                                ? ` [${issue.columns.join(", ")}]`
                                : ""}
                            </div>
                          ))}
                        </div>
                      )}

                      <div className="overflow-x-auto">

                        <table className="w-full text-left text-xs">

                          <thead className="border-b border-slate-800 text-slate-500">
                            <tr>
                              <th className="p-3">Column</th>
                              <th className="p-3">Inferred type</th>
                              <th className="p-3">Distinct</th>
                              <th className="p-3">Missing</th>
                              <th className="p-3">Missing %</th>
                            </tr>
                          </thead>

                          <tbody>

                            {p.column_profiles.map(
                              (column) => (
                                <tr
                                  key={column.name}
                                  className="border-b border-slate-800/60 hover:bg-white/[0.02]"
                                >

                                  <td className="p-3 font-medium">
                                    {column.name}
                                  </td>

                                  <td className="p-3 text-slate-400">
                                    {column.inferred_dtype}
                                  </td>

                                  <td className="p-3">
                                    {number.format(
                                      column.distinct_count
                                    )}
                                  </td>

                                  <td className="p-3">
                                    {number.format(
                                      column.missing_count
                                    )}
                                  </td>

                                  <td className="min-w-32 p-3">

                                    <div className="flex items-center gap-3">

                                      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-800">

                                        <div
                                          className="h-full rounded-full bg-amber-400"
                                          style={{
                                            width: `${Math.min(
                                              100,
                                              column.missing_pct
                                            )}%`,
                                          }}
                                        />

                                      </div>

                                      <span>
                                        {column.missing_pct.toFixed(1)}%
                                      </span>

                                    </div>

                                  </td>

                                </tr>
                              )
                            )}

                          </tbody>

                        </table>

                      </div>

                    </div>
                  )}

                </article>
              );
            })}

          </div>
        )}

      </section>
      
<CleaningPanel />

    </div>
  );
}