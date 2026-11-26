
import { useState } from "react";

import {
  Activity,
  AlertTriangle,
  BarChart3,
  CalendarRange,
  Layers,
  Play,
  ShieldCheck,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

import ForecastBandChart from "../components/charts/ForecastBandChart";

import {
  useForecastReport,
  useRunForecast,
  useForecastRecords,
  useForecastSeries,
  useForecastDimensions,
  useForecastMetrics,
  useForecastHierarchy,
} from "../hooks/useForecast";

const PAGE_SIZE = 25;

function format(
  value: number | null | undefined,
  digits = 1,
) {
  if (value === null || value === undefined) {
    return "—";
  }

  return value.toLocaleString(undefined, {
    maximumFractionDigits: digits,
  });
}

export default function ForecastIntelligence() {
  const [sku, setSku] = useState("");
  const [region, setRegion] = useState("");
  const [family, setFamily] = useState("");

  const [page, setPage] = useState(0);

  const [provisional, setProvisional] =
    useState(false);

  const [tab, setTab] = useState<
    "forecasts" | "accuracy" | "hierarchy"
  >("forecasts");

  const [level, setLevel] =
    useState("portfolio");

  const report = useForecastReport();
  const run = useRunForecast();

  const manifest = report.data;

  const summary = manifest?.summary;

  const ready =
    manifest?.status === "completed" ||
    manifest?.status === "completed_provisional";

  const runId = manifest?.run_id ?? "";

  const dimensions = useForecastDimensions(
    runId,
    ready,
  );

  const filters = {
    run_id: runId,

    sku: sku || undefined,

    region: region || undefined,

    family: family || undefined,
  };

  const series = useForecastSeries(
    filters,
    ready,
  );

  const records = useForecastRecords(
    {
      ...filters,

      limit: PAGE_SIZE,

      offset: page * PAGE_SIZE,
    },
    ready && tab === "forecasts",
  );

  const metrics = useForecastMetrics(
    runId,

    ready && tab === "accuracy",
  );

  const hierarchy = useForecastHierarchy(
    runId,

    level,

    ready && tab === "hierarchy",
  );

  const cards = [
    {
      label: "Forecast records",

      value: format(
        summary?.forecast_rows,
        0,
      ),

      icon: Activity,
    },

    {
      label: "Candidate models",

      value: format(
        summary?.candidate_count,
        0,
      ),

      icon: Layers,
    },

    {
      label: "Forecast horizon",

      value: "19 months",

      icon: CalendarRange,
    },

    {
      label: "Production release",

      value: manifest?.ready_for_production
        ? "Verified"
        : "Blocked",

      icon: ShieldCheck,
    },
  ];

  const total = records.data?.total ?? 0;

  const modelCounts =
    summary?.selected_models ?? {};

  const modelTotal = Object.values(
    modelCounts,
  ).reduce(
    (sum, value) => sum + value,
    0,
  );

  const queryError =
    dimensions.error ||
    series.error ||
    records.error ||
    metrics.error ||
    hierarchy.error;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.22em] text-teal-400">
            Demand Planning / WS4
          </p>

          <h1 className="mt-2 text-2xl font-semibold text-slate-100">
            Forecast Intelligence
          </h1>

          <p className="mt-1 text-sm text-slate-400">
            November 2026 — May 2028
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <label className="flex items-center gap-2 text-xs text-slate-400">
            <input
              type="checkbox"
              checked={provisional}
              onChange={(event) =>
                setProvisional(event.target.checked)
              }
              className="accent-teal-400"
            />

            Allow provisional experiments
          </label>

          <button
            disabled={run.isPending}
            onClick={() => {
              setPage(0);
              run.mutate(provisional);
            }}
            className="flex items-center gap-2 rounded-xl bg-teal-500 px-4 py-2.5 text-sm font-semibold text-slate-950 hover:bg-teal-400 disabled:opacity-50"
          >
            <Play size={16} />

            {run.isPending
              ? "Forecasting…"
              : "Run forecasting"}
          </button>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {cards.map((card) => (
          <div
            key={card.label}
            className="panel p-5"
          >
            <div className="flex items-center justify-between">
              <p className="text-sm text-slate-400">
                {card.label}
              </p>

              <card.icon
                size={18}
                className="text-teal-400"
              />
            </div>

            <p className="mt-4 text-2xl font-semibold text-slate-100">
              {card.value}
            </p>
          </div>
        ))}
      </div>

      {manifest && (
        <div className="panel p-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="text-xs uppercase tracking-wider text-slate-400">
                Latest forecast run
              </p>

              <p className="mt-1 font-medium text-slate-200">
                {manifest.status.replaceAll("_", " ")}
              </p>
            </div>

            <span className="text-xs text-slate-500">
              {manifest.run_id.slice(0, 12)}
            </span>
          </div>

          {manifest.blockers.length > 0 && (
            <div className="mt-4 space-y-2 border-t border-slate-800 pt-4">
              {manifest.blockers.map((blocker) => (
                <div
                  key={blocker}
                  className="flex items-start gap-2 text-sm text-amber-300"
                >
                  <AlertTriangle
                    size={15}
                    className="mt-0.5 shrink-0"
                  />

                  {blocker}
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {run.error && (
        <div className="panel p-4 text-sm text-red-400">
          {run.error.message}
        </div>
      )}

      {!ready ? (
        <div className="panel flex min-h-80 flex-col items-center justify-center gap-4 p-8 text-center">
          <BarChart3
            size={42}
            className="text-slate-600"
          />

          <h2 className="font-semibold text-slate-200">
            Forecast artifacts unavailable
          </h2>

          <p className="max-w-md text-sm leading-relaxed text-slate-400">
            Complete the upstream data cleaning,
            demand reconstruction, feature
            engineering and backtesting stages
            before generating the final forecasts.
          </p>

          {report.isLoading && (
            <p className="text-xs text-slate-500">
              Loading forecast status…
            </p>
          )}

          {report.isError && (
            <p className="text-xs text-slate-500">
              {report.error.message}
            </p>
          )}
        </div>
      ) : (
        <>
          <div className="panel grid gap-3 p-4 md:grid-cols-3">
            <select
              value={family}
              onChange={(event) => {
                setFamily(event.target.value);
                setSku("");
                setPage(0);
              }}
              className="filter-input w-full"
            >
              <option value="">
                All product families
              </option>

              {dimensions.data?.Product_Family.map(
                (value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ),
              )}
            </select>

            <select
              value={sku}
              onChange={(event) => {
                setSku(event.target.value);
                setPage(0);
              }}
              className="filter-input w-full"
            >
              <option value="">All SKUs</option>

              {dimensions.data?.SKU_ID.map(
                (value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ),
              )}
            </select>

            <select
              value={region}
              onChange={(event) => {
                setRegion(event.target.value);
                setPage(0);
              }}
              className="filter-input w-full"
            >
              <option value="">All regions</option>

              {dimensions.data?.Region.map(
                (value) => (
                  <option key={value} value={value}>
                    {value}
                  </option>
                ),
              )}
            </select>
          </div>

          {queryError && (
            <div className="panel p-4 text-sm text-red-400">
              {queryError.message}
            </div>
          )}

          <div className="panel p-5">
            <h2 className="font-semibold text-slate-100">
              Demand forecast
            </h2>

            <p className="mt-1 text-xs text-slate-400">
              Selected point forecast and marginal
              prediction intervals where available.
            </p>

            <div className="mt-5">
              <ForecastBandChart
                data={series.data ?? []}
              />
            </div>
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <div className="panel space-y-4 p-5">
              <h2 className="font-semibold">
                Selected model distribution
              </h2>

              {Object.entries(modelCounts).map(
                ([model, count]) => (
                  <div key={model}>
                    <div className="mb-2 flex justify-between text-sm">
                      <span className="text-slate-400">
                        {model.replaceAll("_", " ")}
                      </span>

                      <span>{count}</span>
                    </div>

                    <div className="h-2 overflow-hidden rounded-full bg-slate-800">
                      <div
                        className="h-full rounded-full bg-teal-400"
                        style={{
                          width: `${
                            modelTotal
                              ? (count / modelTotal) * 100
                              : 0
                          }%`,
                        }}
                      />
                    </div>
                  </div>
                ),
              )}
            </div>

            <div className="panel space-y-4 p-5">
              <h2 className="font-semibold">
                Forecast validation
              </h2>

              {[
                [
                  "Missing point forecasts",

                  summary?.missing_point_forecasts,
                ],

                [
                  "Missing uncertainty intervals",

                  summary?.missing_intervals,
                ],

                [
                  "Unverified interval records",

                  summary?.unverified_intervals,
                ],

                [
                  "Submission records",

                  summary?.submission_rows,
                ],
              ].map(([label, value]) => (
                <div
                  key={String(label)}
                  className="flex justify-between border-b border-slate-800 pb-3 text-sm"
                >
                  <span className="text-slate-400">
                    {label}
                  </span>

                  <span>{value ?? "—"}</span>
                </div>
              ))}
            </div>
          </div>

          <div className="panel overflow-hidden">
            <div className="flex flex-wrap gap-2 border-b border-slate-800 p-4">
              {(
                [
                  "forecasts",
                  "accuracy",
                  "hierarchy",
                ] as const
              ).map((value) => (
                <button
                  key={value}
                  onClick={() => setTab(value)}
                  className={`rounded-lg px-4 py-2 text-sm capitalize ${
                    tab === value
                      ? "bg-teal-500/15 text-teal-400"
                      : "text-slate-400 hover:bg-slate-800"
                  }`}
                >
                  {value}
                </button>
              ))}
            </div>

            {tab === "forecasts" && (
              <>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="bg-slate-900/60 text-xs text-slate-400">
                      <tr>
                        {[
                          "Month",
                          "SKU",
                          "Region",
                          "Point",
                          "P10",
                          "P50",
                          "P90",
                          "Model",
                        ].map((name) => (
                          <th
                            key={name}
                            className="whitespace-nowrap px-4 py-3 font-medium"
                          >
                            {name}
                          </th>
                        ))}
                      </tr>
                    </thead>

                    <tbody>
                      {records.data?.items.map((row) => (
                        <tr
                          key={`${row.Target_Date}-${row.SKU_ID}-${row.Region}`}
                          className="border-t border-slate-800 hover:bg-slate-800/30"
                        >
                          <td className="px-4 py-3">
                            {row.Target_Date.slice(0, 7)}
                          </td>

                          <td className="px-4 py-3 font-medium">
                            {row.SKU_ID}
                          </td>

                          <td className="px-4 py-3">
                            {row.Region}
                          </td>

                          <td className="px-4 py-3 text-teal-400">
                            {format(row.Point_Forecast)}
                          </td>

                          <td className="px-4 py-3">
                            {format(row.P10)}
                          </td>

                          <td className="px-4 py-3">
                            {format(row.P50)}
                          </td>

                          <td className="px-4 py-3">
                            {format(row.P90)}
                          </td>

                          <td className="whitespace-nowrap px-4 py-3 text-xs text-slate-400">
                            {row.Selected_Model?.replaceAll(
                              "_",
                              " ",
                            ) ?? "Unavailable"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                {!records.data?.items.length && (
                  <p className="p-5 text-sm text-slate-500">
                    No matching forecast records.
                  </p>
                )}

                <div className="flex items-center justify-between border-t border-slate-800 p-4">
                  <span className="text-xs text-slate-400">
                    {total.toLocaleString()} records
                  </span>

                  <div className="flex items-center gap-3">
                    <button
                      aria-label="Previous page"
                      disabled={page === 0}
                      onClick={() =>
                        setPage((value) => value - 1)
                      }
                      className="rounded-lg border border-slate-700 p-2 disabled:opacity-30"
                    >
                      <ChevronLeft size={16} />
                    </button>

                    <span className="text-xs">
                      Page {page + 1}
                    </span>

                    <button
                      aria-label="Next page"
                      disabled={
                        (page + 1) * PAGE_SIZE >= total
                      }
                      onClick={() =>
                        setPage((value) => value + 1)
                      }
                      className="rounded-lg border border-slate-700 p-2 disabled:opacity-30"
                    >
                      <ChevronRight size={16} />
                    </button>
                  </div>
                </div>
              </>
            )}

            {tab === "accuracy" && (
              <div className="overflow-x-auto p-4">
                <p className="mb-4 text-xs text-slate-400">
                  Historical holdout results — entire
                  evaluation portfolio, not the SKU filter.
                </p>

                <table className="w-full text-left text-sm">
                  <thead className="text-xs text-slate-400">
                    <tr>
                      {[
                        "Model",
                        "Coverage",
                        "WAPE %",
                        "MAE",
                        "RMSE",
                        "Bias %",
                      ].map((value) => (
                        <th
                          key={value}
                          className="px-3 py-3"
                        >
                          {value}
                        </th>
                      ))}
                    </tr>
                  </thead>

                  <tbody>
                    {metrics.data?.map((row) => (
                      <tr
                        key={row.Model}
                        className="border-t border-slate-800"
                      >
                        <td className="px-3 py-3">
                          {row.Model.replaceAll("_", " ")}
                        </td>

                        <td className="px-3 py-3">
                          {row.coverage === null
                            ? "—"
                            : `${format(row.coverage * 100)}%`}
                        </td>

                        <td className="px-3 py-3 text-teal-400">
                          {format(row.wape, 3)}
                        </td>

                        <td className="px-3 py-3">
                          {format(row.mae, 3)}
                        </td>

                        <td className="px-3 py-3">
                          {format(row.rmse, 3)}
                        </td>

                        <td className="px-3 py-3">
                          {format(row.bias_pct, 3)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {tab === "hierarchy" && (
              <div className="space-y-4 p-4">
                <select
                  className="filter-input"
                  value={level}
                  onChange={(event) =>
                    setLevel(event.target.value)
                  }
                >
                  {[
                    "portfolio",
                    "family",
                    "region",
                    "family_region",
                    "sku",
                    "sku_region",
                  ].map((value) => (
                    <option key={value} value={value}>
                      {value.replaceAll("_", " ")}
                    </option>
                  ))}
                </select>

                <p className="text-xs text-slate-400">
                  Hierarchy totals are calculated from
                  all requested forecast keys. First
                  200 returned records shown.
                </p>

                <div className="max-h-[500px] overflow-auto">
                  <table className="w-full text-left text-sm">
                    <thead className="text-xs text-slate-400">
                      <tr>
                        <th className="p-3">Month</th>
                        <th className="p-3">Node</th>
                        <th className="p-3">Demand</th>
                        <th className="p-3">Coverage</th>
                      </tr>
                    </thead>

                    <tbody>
                      {hierarchy.data
                        ?.slice(0, 200)
                        .map((row) => (
                          <tr
                            key={`${row.Node_ID}-${row.Target_Date}`}
                            className="border-t border-slate-800"
                          >
                            <td className="p-3">
                              {row.Target_Date.slice(0, 7)}
                            </td>

                            <td className="p-3">
                              {(
                                JSON.parse(
                                  row.Node_ID,
                                ) as string[]
                              ).join(" / ")}
                            </td>

                            <td className="p-3 text-teal-400">
                              {format(row.Point_Forecast)}
                            </td>

                            <td className="p-3">
                              {format(row.Coverage * 100)}%
                            </td>
                          </tr>
                        ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
