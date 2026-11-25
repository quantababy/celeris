
import {
  ShieldCheck,
  Database,
  GitMerge,
  AlertTriangle,
  CheckCircle2,
  Play,
  LoaderCircle,
  FileCheck,
} from "lucide-react";

import {
  useCleaningReport,
  useRunCleaning,
} from "../../hooks/useCleaning";

import MetricCard from "./MetricCard";
import StatusBadge from "./StatusBadge";
import EmptyState from "./EmptyState";

import CleaningImpactChart from
  "../charts/CleaningImpactChart";

const number = new Intl.NumberFormat("en-US");

function format(value?: number) {

  return value === undefined
    ? "—"
    : number.format(value);
}

const gridColors: Record<string, string> = {
  observed: "#14b8a6",
  true_zero: "#60a5fa",
  structural: "#94a3b8",
  unknown: "#f59e0b",
};

export default function CleaningPanel() {

  const report = useCleaningReport();

  const run = useRunCleaning();

  const data = report.data;

  const summary = data?.summary;

  const gridCounts = (
    summary?.grid_status_counts ?? {}
  );

  const gridTotal = Object.values(
    gridCounts
  ).reduce(
    (total, value) => total + value,
    0
  );

  const artifacts = Object.entries(
    data?.artifacts ?? {}
  );

  return (
    <div className="space-y-6">

      <section className="panel p-6">

        <div className="flex flex-wrap items-center justify-between gap-4">

          <div className="flex items-center gap-3">

            <div className="rounded-xl bg-teal-400/10 p-3">

              <ShieldCheck
                size={24}
                className="text-teal-400"
              />

            </div>

            <div>

              <h2 className="text-lg font-semibold">
                Data Cleaning Engine
              </h2>

              <p className="mt-1 text-xs text-slate-500">
                WS1 · Rules R01–R10 · Auditable execution
              </p>

            </div>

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
              ? "Cleaning datasets..."
              : "Run cleaning"}

          </button>

        </div>

        {run.isError && (

          <p
            role="alert"
            className="mt-4 text-sm text-red-400"
          >
            {run.error.message}
          </p>

        )}

        {report.isError && !data && (

          <p className="mt-4 text-xs text-amber-400">
            No report could be loaded.
            Run cleaning or check backend connectivity.
          </p>

        )}

        {data && (

          <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-800 pt-4">

            <StatusBadge
              status={
                data.status === "failed"
                  ? "error"
                  : data.ready_for_forecasting
                    ? "success"
                    : "warning"
              }
              label={
                data.status.replaceAll("_", " ")
              }
            />

            <span className="text-xs text-slate-500">
              Run {data.run_id.slice(0, 12)}
              {" · "}
              {data.duration_seconds.toFixed(3)}s
            </span>

          </div>

        )}

      </section>

      <div className="grid gap-4 sm:grid-cols-2 2xl:grid-cols-4">

        <MetricCard
          title="Raw sales records"
          value={format(summary?.raw_sales_rows)}
          description="Original transaction count"
          icon={Database}
        />

        <MetricCard
          title="Duplicates removed"
          value={format(summary?.removed_duplicates)}
          description="Resolved repeated record IDs"
          icon={GitMerge}
        />

        <MetricCard
          title="Eligible transactions"
          value={format(summary?.eligible_transactions)}
          description="Approved for monthly aggregation"
          icon={CheckCircle2}
        />

        <MetricCard
          title="Unresolved records"
          value={format(summary?.unresolved_transactions)}
          description="Excluded pending investigation"
          icon={AlertTriangle}
        />

      </div>

      {!!data?.blockers.length && (

        <section className="panel p-5">

          <div className="flex items-center gap-2">

            <AlertTriangle
              size={19}
              className="text-amber-400"
            />

            <h2 className="font-semibold">
              Pipeline blockers
            </h2>

          </div>

          <div className="mt-4 space-y-2">

            {data.blockers.map(
              (blocker, index) => (

                <div
                  key={index}
                  className="rounded-lg border border-amber-500/10 bg-amber-500/5 p-3 text-xs text-amber-300"
                >
                  {blocker}
                </div>

              )
            )}

          </div>

        </section>

      )}

      <div className="grid gap-5 xl:grid-cols-2">

        <section className="panel p-5">

          <h2 className="font-semibold">
            Cleaning Rule Impact
          </h2>

          <p className="mt-1 text-xs text-slate-500">
            Audit entries generated by each rule
          </p>

          <div className="mt-4">

            <CleaningImpactChart
              values={summary?.audit?.by_rule ?? {}}
            />

          </div>

        </section>

        <section className="panel p-5">

          <h2 className="font-semibold">
            Monthly Demand Grid
          </h2>

          <p className="mt-1 text-xs text-slate-500">
            Observed, structural and missing demand
          </p>

          {!gridTotal ? (

            <div className="mt-4">

              <EmptyState
                title="Demand grid unavailable"
                description="The grid requires processed sales and product master data."
              />

            </div>

          ) : (

            <div className="mt-8 space-y-6">

              <div>

                <p className="text-xs text-slate-500">
                  Total monthly observations
                </p>

                <p className="mt-2 text-3xl font-semibold">
                  {number.format(gridTotal)}
                </p>

              </div>

              <div className="flex h-4 overflow-hidden rounded-full bg-slate-800">

                {Object.entries(gridCounts).map(
                  ([status, count]) => (

                    <div
                      key={status}
                      title={`${status}: ${count}`}
                      style={{
                        width: `${count / gridTotal * 100}%`,
                        backgroundColor:
                          gridColors[status] || "#64748b",
                      }}
                    />

                  )
                )}

              </div>

              {Object.entries(gridCounts).map(
                ([status, count]) => (

                  <div
                    key={status}
                    className="flex items-center gap-3 text-sm"
                  >

                    <span
                      className="h-3 w-3 rounded-sm"
                      style={{
                        backgroundColor:
                          gridColors[status] || "#64748b",
                      }}
                    />

                    <span className="flex-1 capitalize text-slate-400">
                      {status.replaceAll("_", " ")}
                    </span>

                    <span>
                      {number.format(count)}
                    </span>

                    <span className="w-16 text-right text-slate-500">
                      {(count / gridTotal * 100).toFixed(1)}%
                    </span>

                  </div>

                )
              )}

            </div>

          )}

        </section>

      </div>

      <section className="panel p-5">

        <div className="mb-5 flex items-center gap-3">

          <FileCheck
            size={20}
            className="text-teal-400"
          />

          <h2 className="font-semibold">
            Generated Artifacts
          </h2>

        </div>

        {!artifacts.length ? (

          <EmptyState
            title="No cleaning artifacts available"
            description="Parquet datasets and quality reports will appear after a successful cleaning execution."
          />

        ) : (

          <div className="overflow-x-auto">

            <table className="w-full text-left text-xs">

              <thead className="border-b border-slate-800 text-slate-500">

                <tr>

                  <th className="p-3">Artifact</th>

                  <th className="p-3">Rows</th>

                  <th className="p-3">Size</th>

                  <th className="p-3">SHA-256</th>

                </tr>

              </thead>

              <tbody>

                {artifacts.map(
                  ([name, artifact]) => (

                    <tr
                      key={name}
                      className="border-b border-slate-800/60"
                    >

                      <td className="p-3 font-medium">
                        {name}
                      </td>

                      <td className="p-3">
                        {artifact.rows === null
                          ? "—"
                          : number.format(artifact.rows)}
                      </td>

                      <td className="p-3">
                        {(artifact.size_bytes / 1024).toFixed(1)}
                        {" KB"}
                      </td>

                      <td
                        className="p-3 font-mono text-slate-500"
                        title={artifact.sha256}
                      >
                        {artifact.sha256.slice(0, 12)}...
                      </td>

                    </tr>

                  )
                )}

              </tbody>

            </table>

          </div>

        )}

      </section>

    </div>
  );
}
