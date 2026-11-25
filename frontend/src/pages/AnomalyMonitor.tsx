import { useState } from "react";

import {
  ScanLine,
  CalendarCheck,
  CalendarRange,
  PackageX,
  Database,
  Play,
  LoaderCircle,
  ChevronLeft,
  ChevronRight,
  AlertTriangle,
} from "lucide-react";

import {
  useAnomalyReport,
  useRunAnomalies,
  useAnomalyRegister,
  useDemandSeries,
  useAnomalyDimensions,
  useQualityAnomalies,
} from "../hooks/useAnomalies";

import { useFilterStore } from
  "../store/filterStore";

import MetricCard from
  "../components/ui/MetricCard";

import StatusBadge from
  "../components/ui/StatusBadge";

import EmptyState from
  "../components/ui/EmptyState";

import DemandReconstructionChart from
  "../components/charts/DemandReconstructionChart";

import CleaningImpactChart from
  "../components/charts/CleaningImpactChart";


const number = new Intl.NumberFormat(
  "en-US",
  { maximumFractionDigits: 2 }
);

const taxonomy: Record<string, string> = {
  A01: "Demand spike",
  A02: "Demand drop",
  A03: "Unexpected zero",
  A04: "Seasonal deviation",
  A05: "Ordering-cycle deviation",
  A06: "Upward structural shift",
  A07: "Downward structural shift",
  A08: "Price-scale anomaly",
  A09: "Revenue inconsistency",
  A10: "Corrupted record",
  A11: "Lifecycle conflict",
  A12: "Business event",
  A13: "Stockout",
  A14: "Unknown demand",
};

function format(
  value?: number | null
) {

  return value === undefined || value === null
    ? "—"
    : number.format(value);
}

const PAGE_SIZE = 50;

export default function AnomalyMonitor() {

  const report = useAnomalyReport();
  const run = useRunAnomalies();

  const { filters } = useFilterStore();

  const [sku, setSku] = useState("");
  const [region, setRegion] = useState("");
  const [classification, setClassification] =
    useState("");

  const [offset, setOffset] = useState(0);

  const [qualityOffset, setQualityOffset] =
    useState(0);

  const [tab, setTab] = useState<
    "demand" | "quality"
  >("demand");

  const data = report.data;

  const summary = data?.summary;

  const runId = data?.run_id ?? "";

  const ready = !!data && (
    data.status === "completed_provisional"
    || data.status === "completed"
  );

  const invalidDates = Boolean(
    filters.startDate
    && filters.endDate
    && filters.startDate > filters.endDate
  );

  const commonFilters = {
    run_id: runId,
    sku: sku || undefined,
    region: region || undefined,
    start: filters.startDate || undefined,
    end: filters.endDate || undefined,
  };

  const register = useAnomalyRegister(
    {
      ...commonFilters,
      anomaly: classification || undefined,
      limit: PAGE_SIZE,
      offset,
    },
    ready && !invalidDates
  );

  const series = useDemandSeries(
    commonFilters,
    ready && !invalidDates
  );

  const dimensions = useAnomalyDimensions(
    runId,
    ready
  );

  const quality = useQualityAnomalies(
    runId,
    qualityOffset,
    ready && tab === "quality"
  );

  const currentOffset =
    tab === "demand"
      ? offset
      : qualityOffset;

  const total =
    tab === "demand"
      ? register.data?.total ?? 0
      : quality.data?.total ?? 0;

  function changePage(
    value: number
  ) {

    if (tab === "demand") {
      setOffset(value);
    } else {
      setQualityOffset(value);
    }
  }

  return (
    <div className="space-y-6">

      <section className="flex flex-wrap items-center justify-between gap-4">

        <div>

          <p className="text-xs font-semibold uppercase tracking-widest text-teal-400">
            Workstream 02
          </p>

          <h1 className="mt-2 text-3xl font-semibold text-white">
            Anomaly Monitor
          </h1>

          <p className="mt-2 text-sm text-slate-400">
            Context-aware anomaly detection,
            stockout analysis and demand reconstruction.
          </p>

        </div>

        <button
          onClick={() => {
            setOffset(0);
            setQualityOffset(0);
            run.mutate();
          }}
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
            ? "Analyzing demand..."
            : "Run analysis"}

        </button>

      </section>

      {data && (

        <section className="panel flex flex-wrap items-center justify-between gap-3 p-4">

          <StatusBadge
            status={
              data.status === "failed"
                ? "error"
                : data.ready_for_features
                  ? "success"
                  : "warning"
            }
            label={
              data.status.replaceAll("_", " ")
            }
          />

          <span className="text-xs text-slate-500">
            WS2 run: {runId.slice(0, 12)}
            {" · "}
            {data.duration_seconds.toFixed(3)}s
          </span>

        </section>

      )}

      {run.isError && (

        <p
          role="alert"
          className="rounded-lg bg-red-500/10 p-4 text-sm text-red-400"
        >
          {run.error.message}
        </p>

      )}

      {report.isError && !data && (

        <p className="text-sm text-amber-400">
          No analysis report could be loaded.
          Run analysis or verify backend connectivity.
        </p>

      )}

      <p className="text-xs text-slate-500">
        Summary metrics below describe the complete latest run.
        Detailed charts and demand records use the selected filters.
      </p>

      <div className="grid gap-4 sm:grid-cols-2 2xl:grid-cols-4">

        <MetricCard
          title="Monthly anomalies"
          value={format(summary?.monthly_anomalies)}
          description="Final flagged monthly observations"
          icon={ScanLine}
        />

        <MetricCard
          title="Expected patterns"
          value={format(summary?.expected_patterns)}
          description="Contextually resolved seasonal flags"
          icon={CalendarCheck}
        />

        <MetricCard
          title="Business events"
          value={format(summary?.event_candidates)}
          description="Candidate event attribution"
          icon={CalendarRange}
        />

        <MetricCard
          title="Verified stockouts"
          value={format(summary?.confirmed_stockouts)}
          description="Accounting-supported supply constraints"
          icon={PackageX}
        />

        <MetricCard
          title="Quality issues"
          value={format(summary?.quality_issues)}
          description="Source-record issues, separate from monthly flags"
          icon={Database}
        />

        <MetricCard
          title="Net demand adjustment"
          value={format(summary?.net_demand_adjustment)}
          description="Net reconstructed units minus observed units"
          icon={PackageX}
        />

        <MetricCard
          title="Adjusted observations"
          value={format(summary?.adjusted_observations)}
          description="Demand values adjusted through accounting"
          icon={ScanLine}
        />

        <MetricCard
          title="Unknown demand"
          value={format(
            summary?.unknown_demand_observations
          )}
          description="Non-structural unresolved observations"
          icon={AlertTriangle}
        />

      </div>

      {!!data?.blockers.length && (

        <section className="panel space-y-3 p-5">

          <h2 className="font-semibold text-amber-400">
            Pipeline blockers
          </h2>

          {data.blockers.map(
            (blocker, index) => (

              <p
                key={index}
                className="rounded-lg bg-amber-500/5 p-3 text-sm text-amber-300"
              >
                {blocker}
              </p>

            )
          )}

        </section>

      )}

      <section className="panel p-5">

        <h2 className="mb-4 font-semibold">
          Demand analysis filters
        </h2>

        <div className="grid gap-3 sm:grid-cols-3">

          <label>

            <span className="mb-2 block text-xs text-slate-500">
              SKU
            </span>

            <select
              className="filter-input"
              value={sku}
              disabled={!ready}
              onChange={(event) => {
                setSku(event.target.value);
                setOffset(0);
              }}
            >

              <option value="">All SKUs</option>

              {dimensions.data?.SKU_ID.map(
                (value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                )
              )}

            </select>

          </label>

          <label>

            <span className="mb-2 block text-xs text-slate-500">
              Region
            </span>

            <select
              className="filter-input"
              value={region}
              disabled={!ready}
              onChange={(event) => {
                setRegion(event.target.value);
                setOffset(0);
              }}
            >

              <option value="">All regions</option>

              {dimensions.data?.Region.map(
                (value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                )
              )}

            </select>

          </label>

          <label>

            <span className="mb-2 block text-xs text-slate-500">
              Register classification
            </span>

            <select
              className="filter-input"
              value={classification}
              disabled={!ready}
              onChange={(event) => {
                setClassification(event.target.value);
                setOffset(0);
              }}
            >

              <option value="">All classifications</option>

              {Object.entries(taxonomy).map(
                ([code, label]) => (

                  <option key={code} value={code}>
                    {code} — {label}
                  </option>

                )
              )}

            </select>

          </label>

        </div>

        {invalidDates && (

          <p className="mt-3 text-xs text-red-400">
            Correct the global date range to continue.
          </p>

        )}

      </section>

      <div className="grid gap-5 xl:grid-cols-[1.6fr_1fr]">

        <section className="panel p-5">

          <h2 className="mb-5 font-semibold">
            Observed vs Unconstrained Demand
          </h2>

          {series.isError ? (

            <p className="text-sm text-red-400">
              {series.error.message}
            </p>

          ) : (

            <DemandReconstructionChart
              data={series.data ?? []}
            />

          )}

        </section>

        <section className="panel p-5">

          <h2 className="mb-2 font-semibold">
            Classification Distribution
          </h2>

          <p className="mb-5 text-xs text-slate-500">
            Complete latest analysis run
          </p>

          <CleaningImpactChart
            values={summary?.by_anomaly ?? {}}
          />

        </section>

      </div>

      <section className="panel p-5">

        <div className="mb-5 flex flex-wrap gap-2">

          <button
            onClick={() => setTab("demand")}
            className={`rounded-lg px-4 py-2 text-sm ${
              tab === "demand"
                ? "bg-teal-400/10 text-teal-300"
                : "text-slate-400"
            }`}
          >
            Monthly anomaly register
          </button>

          <button
            onClick={() => setTab("quality")}
            className={`rounded-lg px-4 py-2 text-sm ${
              tab === "quality"
                ? "bg-teal-400/10 text-teal-300"
                : "text-slate-400"
            }`}
          >
            Source quality issues
          </button>

        </div>

        {tab === "demand" && register.isError && (

          <p className="mb-4 text-sm text-red-400">
            {register.error.message}
          </p>

        )}

        {tab === "quality" && quality.isError && (

          <p className="mb-4 text-sm text-red-400">
            {quality.error.message}
          </p>

        )}

        {tab === "demand" ? (

          !register.data?.rows.length ? (

            <EmptyState
              title="No monthly anomalies available"
              description="Run analysis or change the current filters."
            />

          ) : (

            <div className="overflow-x-auto">

              <table className="w-full text-left text-xs">

                <thead className="border-b border-slate-800 text-slate-500">

                  <tr>
                    <th className="p-3">Month</th>
                    <th className="p-3">SKU</th>
                    <th className="p-3">Region</th>
                    <th className="p-3">Classification</th>
                    <th className="p-3">Observed</th>
                    <th className="p-3">Demand</th>
                    <th className="p-3">Resolution</th>
                    <th className="p-3">Evidence</th>
                  </tr>

                </thead>

                <tbody>

                  {register.data.rows.map((row) => (

                    <tr
                      key={`${row.Date}|${row.SKU_ID}|${row.Region}`}
                      className="border-b border-slate-800/60"
                    >

                      <td className="p-3 whitespace-nowrap">
                        {row.Date.slice(0, 7)}
                      </td>

                      <td className="p-3">
                        {row.SKU_ID}
                      </td>

                      <td className="p-3">
                        {row.Region}
                      </td>

                      <td className="p-3 text-teal-300">
                        {row.final_anomaly}
                        {" · "}
                        {taxonomy[row.final_anomaly ?? ""] ?? "Unknown"}
                      </td>

                      <td className="p-3">
                        {format(row.Units_Observed)}
                      </td>

                      <td className="p-3">
                        {format(row.Demand_Unconstrained)}
                      </td>

                      <td className="p-3">
                        <StatusBadge
                          status={
                            row.final_resolution === "confirmed_stockout"
                              ? "success"
                              : "warning"
                          }
                          label={
                            row.final_resolution.replaceAll("_", " ")
                          }
                        />
                      </td>

                      <td className="min-w-48 p-3 text-slate-400">
                        {row.resolution_reason}
                      </td>

                    </tr>

                  ))}

                </tbody>

              </table>

            </div>

          )

        ) : (

          !quality.data?.rows.length ? (

            <EmptyState
              title="No quality anomalies available"
              description="Source-record issues are extracted from the WS1 audit ledger."
            />

          ) : (

            <div className="overflow-x-auto">

              <table className="w-full text-left text-xs">

                <thead className="border-b border-slate-800 text-slate-500">

                  <tr>
                    <th className="p-3">Source</th>
                    <th className="p-3">Row</th>
                    <th className="p-3">Classification</th>
                    <th className="p-3">Before</th>
                    <th className="p-3">After</th>
                    <th className="p-3">Resolution</th>
                  </tr>

                </thead>

                <tbody>

                  {quality.data.rows.map((row) => (

                    <tr
                      key={row.issue_id}
                      className="border-b border-slate-800/60"
                    >

                      <td className="p-3">
                        {row.filename}
                      </td>

                      <td className="p-3">
                        {row.row_reference}
                      </td>

                      <td className="p-3 text-amber-300">
                        {row.final_anomaly}
                        {" · "}
                        {row.anomaly_title}
                      </td>

                      <td className="max-w-48 truncate p-3">
                        {row.before ?? "—"}
                      </td>

                      <td className="max-w-48 truncate p-3">
                        {row.after ?? "—"}
                      </td>

                      <td className="p-3">
                        {row.final_resolution.replaceAll("_", " ")}
                      </td>

                    </tr>

                  ))}

                </tbody>

              </table>

            </div>

          )

        )}

        <div className="mt-5 flex items-center justify-between border-t border-slate-800 pt-4">

          <span className="text-xs text-slate-500">
            {total > 0
              ? `${currentOffset + 1}–${Math.min(
                  currentOffset + PAGE_SIZE,
                  total
                )} of ${number.format(total)}`
              : "0 records"}
          </span>

          <div className="flex gap-2">

            <button
              aria-label="Previous page"
              disabled={currentOffset === 0}
              onClick={() =>
                changePage(
                  Math.max(
                    0,
                    currentOffset - PAGE_SIZE
                  )
                )
              }
              className="rounded-lg border border-slate-700 p-2 disabled:opacity-30"
            >
              <ChevronLeft size={16} />
            </button>

            <button
              aria-label="Next page"
              disabled={
                currentOffset + PAGE_SIZE >= total
              }
              onClick={() =>
                changePage(
                  currentOffset + PAGE_SIZE
                )
              }
              className="rounded-lg border border-slate-700 p-2 disabled:opacity-30"
            >
              <ChevronRight size={16} />
            </button>

          </div>

        </div>

      </section>

    </div>
  );
}