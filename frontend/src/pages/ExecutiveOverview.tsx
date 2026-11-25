
import {
  Database,
  CalendarRange,
  Server,
  TrendingUp,
  Workflow,
  Circle,
  ArrowUpRight,
} from "lucide-react";

import { Link } from "react-router-dom";

import { useSystemHealth } from "../hooks/useSystemHealth";
import MetricCard from "../components/ui/MetricCard";
import EmptyState from "../components/ui/EmptyState";
import StatusBadge from "../components/ui/StatusBadge";

const pipelineStages = [
  {
    title: "Ingest and profile",
    detail: "Raw datasets and initial quality profile",
  },
  {
    title: "Data Cleaning",
    detail: "WS1 — Standardization and issue ledger",
  },
  {
    title: "Anomaly Detection",
    detail: "WS2 — Errors, events and stockouts",
  },
  {
    title: "Features & Drivers",
    detail: "WS3 — Origin features and macro lags",
  },
  {
    title: "Forecast & Backtest",
    detail: "WS4 — Models, quantiles and evaluation",
  },
  {
    title: "Control Tower Analytics",
    detail: "WS5 — Analytical views and planning",
  },
  {
    title: "Verification & Packaging",
    detail: "Submission validation and deployment",
  },
];

export default function ExecutiveOverview() {
  const health = useSystemHealth();

  const data = health.isError
    ? undefined
    : health.data;

  const datasets = data?.datasets;
  const window = data?.forecast_window;

  return (
    <div className="space-y-6">
      <section className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-teal-400">
            Portfolio Intelligence
          </p>

          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-white">
            Executive Overview
          </h1>

          <p className="mt-2 text-sm text-slate-400">
            Monitor demand, forecast readiness and planning operations.
          </p>
        </div>

        <StatusBadge
          status="neutral"
          label="Development workspace"
        />
      </section>

      {health.isError && (
        <div role="alert" className="rounded-xl border border-red-500/20 bg-red-500/5 p-4 text-sm text-red-400">
          Backend connection unavailable. Ensure FastAPI
          is running on port 8000.
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 2xl:grid-cols-4">
        <MetricCard
          title="Raw datasets"
          value={
            datasets
              ? `${datasets.found} / ${datasets.expected}`
              : "—"
          }
          description="CSV files detected by the backend"
          icon={Database}
        />

        <MetricCard
          title="Forecast horizon"
          value={
            window
              ? `${window.horizon_months} months`
              : "—"
          }
          description={
            window
              ? `${window.start.slice(0, 7)} to ${window.end.slice(0, 7)}`
              : "Awaiting backend configuration"
          }
          icon={CalendarRange}
        />

        <MetricCard
          title="Backend version"
          value={data?.version || "—"}
          description={
            data
              ? `${data.environment} environment`
              : "Backend unavailable"
          }
          icon={Server}
        />

        <MetricCard
          title="Dataset validation"
          value={
            datasets
              ? datasets.ready
                ? "Ready"
                : "Pending"
              : "—"
          }
          description="Validated data readiness"
          icon={TrendingUp}
        />
      </div>

      <div className="grid gap-5 xl:grid-cols-[1.35fr_1fr]">
        <section className="panel p-6">
          <div className="mb-6 flex items-center gap-3">
            <Workflow size={20} className="text-teal-400" />

            <div>
              <h2 className="font-semibold">
                Processing Pipeline
              </h2>

              <p className="mt-1 text-xs text-slate-500">
                Planned workstreams — execution monitoring pending
              </p>
            </div>
          </div>

          <div className="space-y-3">
            {pipelineStages.map((stage, index) => (
              <div
                key={stage.title}
                className="flex items-center gap-4 rounded-xl border border-slate-800 bg-slate-900/40 p-4"
              >
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-slate-800 text-sm font-medium text-slate-400">
                  {String(index + 1).padStart(2, "0")}
                </div>

                <div className="min-w-0 flex-1">
                  <p className="text-sm font-medium">
                    {stage.title}
                  </p>

                  <p className="mt-1 text-xs text-slate-500">
                    {stage.detail}
                  </p>
                </div>

                <Circle size={14} className="shrink-0 text-slate-600" />
              </div>
            ))}
          </div>
        </section>

        <section className="panel p-6">
          <div className="mb-6 flex items-center justify-between">
            <h2 className="font-semibold">
              Dataset Inventory
            </h2>

            <Link
              to="/data-health"
              className="flex items-center gap-1 text-xs text-teal-400 hover:text-teal-300"
            >
              Data health
              <ArrowUpRight size={13} />
            </Link>
          </div>

          {datasets?.files.length ? (
            <div className="space-y-3">
              {datasets.files.map((file) => (
                <div
                  key={file}
                  className="flex items-center gap-3 rounded-lg border border-slate-800 p-3"
                >
                  <Database
                    size={17}
                    className="shrink-0 text-teal-400"
                  />

                  <span className="min-w-0 flex-1 break-all text-sm">
                    {file}
                  </span>

                  <StatusBadge
                    status="neutral"
                    label="Detected"
                  />
                </div>
              ))}
            </div>
          ) : (
            <EmptyState
              title={
                datasets
                  ? "No datasets detected"
                  : "Dataset inventory unavailable"
              }
              description="Raw CSV files should be placed in backend/data/raw. Validation will be performed during the ingestion stage."
            />
          )}
        </section>
      </div>

      <section className="panel p-6">
        <h2 className="mb-5 font-semibold">
          Demand & Revenue Intelligence
        </h2>

        <EmptyState
          title="Forecast outputs not available"
          description="Historical demand, revenue trends and the 19-month probabilistic forecast will be displayed here after the modelling pipeline has completed."
        />
      </section>
    </div>
  );
}
