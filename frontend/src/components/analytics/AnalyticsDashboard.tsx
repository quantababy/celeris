
import { useState } from "react";

import {
  Activity,
  AlertTriangle,
  BarChart3,
  CheckCircle2,
  Database,
  Layers,
  RefreshCw,
  ShieldCheck,
  TrendingUp,
  PackageX,
} from "lucide-react";

import {
  ResponsiveContainer,
  BarChart,
  Bar,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ReferenceLine,
} from "recharts";

import AnalyticsFilters from "./AnalyticsFilters";
import DemandTimeline from "./DemandTimeline";
import ContributionChart from "./ContributionChart";

import {
  usePipelineStatus,
  useAnalyticsDimensions,
  useAnalytics,
} from "../../hooks/useAnalytics";

import type {
  AnalyticsFilters as FilterValues,
} from "../../types/analytics";

interface Props {
  mode: "executive" | "explorer";
}

function format(
  value: number | null | undefined,
  digits = 1,
) {
  return value === null || value === undefined
    ? "—"
    : value.toLocaleString(undefined, {
        maximumFractionDigits: digits,
      });
}

function percent(
  value: number | null | undefined,
  scale = 1,
) {
  return value === null || value === undefined
    ? "—"
    : `${format(value * scale)}%`;
}

const MONTHS = [
  "Jan", "Feb", "Mar",
  "Apr", "May", "Jun",
  "Jul", "Aug", "Sep",
  "Oct", "Nov", "Dec",
];

const TOOLTIP_STYLE = {
  background: "#101a2b",
  border: "1px solid #334155",
  borderRadius: 12,
  color: "#e2e8f0",
};

export default function AnalyticsDashboard({
  mode,
}: Props) {
  const [filters, setFilters] =
    useState<FilterValues>({});

  const pipeline = usePipelineStatus();

  const anomalyStage =
    pipeline.data?.anomalies;

  const runId = anomalyStage?.run_id ?? "";

  const available =
    Boolean(runId) &&
    (
      anomalyStage?.status === "completed" ||
      anomalyStage?.status === "completed_provisional"
    );

  const dimensions = useAnalyticsDimensions(
    runId,
    available,
  );

  const validDates = !(
    filters.start &&
    filters.end &&
    filters.start > filters.end
  );

  const queries = useAnalytics(
    {
      ...filters,
      run_id: runId,
    },

    available && validDates,
  );

  const summary = queries.summary.data;

  const history =
    queries.monthly.data?.items ?? [];

  const outlook = queries.outlook.data;

  const growth =
    queries.growth.data?.items ?? [];

  const latestGrowth = growth.at(-1);

  const seasonality =
    queries.seasonality.data?.items.map(
      (row) => ({
        ...row,

        month:
          MONTHS[row.calendar_month - 1],
      }),
    ) ?? [];

  const metrics = [
    {
      label: "Known demand",

      value: format(
        summary?.demand_known_units,
      ),

      detail: "Unconstrained known units",

      icon: Activity,
    },

    {
      label: "Latest YoY growth",

      value: percent(
        latestGrowth?.yoy_growth_pct,
      ),

      detail: `Comparable coverage: ${percent(
        latestGrowth?.comparison_coverage,
        100,
      )}`,

      icon: TrendingUp,
    },

    {
      label: "Demand coverage",

      value: percent(
        summary?.demand_coverage,
        100,
      ),

      detail: `${format(
        summary?.unknown_demand_rows,
        0,
      )} unknown observations`,

      icon: ShieldCheck,
    },

    {
      label: "Confirmed stockouts",

      value: format(
        summary?.confirmed_stockout_rows,
        0,
      ),

      detail: "Affected SKU-region-months",

      icon: PackageX,
    },

    {
      label: "Demand adjustment",

      value: format(
        summary?.net_demand_adjustment,
      ),

      detail: "Net recorded reconstruction adjustment",

      icon: Database,
    },

    {
      label: "Product coverage",

      value: format(
        summary?.sku_count,
        0,
      ),

      detail: `${format(
        summary?.region_count,
        0,
      )} regions · ${format(
        summary?.family_count,
        0,
      )} families`,

      icon: Layers,
    },
  ];

  const errors = [
    pipeline.error,
    dimensions.error,
    queries.summary.error,
    queries.monthly.error,
    queries.families.error,
    queries.regions.error,
    queries.seasonality.error,
    queries.growth.error,
    queries.outlook.error,
  ].filter(
    (error): error is Error =>
      error instanceof Error,
  );

  const loading =
    available &&
    (
      queries.summary.isLoading ||
      queries.monthly.isLoading
    );

  async function refresh() {
    await pipeline.refetch();

    if (available) {
      await Promise.all([
        dimensions.refetch(),
        ...Object.values(queries).map(
          (query) => query.refetch(),
        ),
      ]);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-teal-400">
            Celeris / Business Intelligence
          </p>

          <h1 className="mt-2 text-2xl font-semibold text-slate-100">
            {mode === "executive"
              ? "Executive Control Tower"
              : "Demand Explorer"}
          </h1>

          <p className="mt-1 text-sm text-slate-400">
            {mode === "executive"
              ? "Portfolio demand, growth and planning exposure"
              : "Explore demand trends, seasonality and product contributions"}
          </p>
        </div>

        <button
          onClick={() => void refresh()}
          disabled={pipeline.isFetching}
          className="flex items-center gap-2 rounded-xl border border-slate-700 px-4 py-2 text-sm hover:bg-slate-800 disabled:opacity-50"
        >
          <RefreshCw
            size={15}
            className={
              pipeline.isFetching
                ? "animate-spin"
                : ""
            }
          />

          Refresh
        </button>
      </div>

      {errors.length > 0 && (
        <div className="panel space-y-2 p-4">
          {Array.from(
            new Set(
              errors.map(
                (error) => error.message,
              ),
            ),
          ).map((message) => (
            <p
              key={message}
              className="flex items-start gap-2 text-sm text-amber-300"
            >
              <AlertTriangle
                size={16}
                className="shrink-0"
              />

              {message}
            </p>
          ))}
        </div>
      )}

      {mode === "executive" && (
        <div className="panel p-5">
          <div className="mb-4 flex items-center justify-between">
            <h2 className="font-semibold">
              Pipeline readiness
            </h2>

            <span className="text-xs text-slate-500">
              Live backend status
            </span>
          </div>

          <div className="grid gap-3 md:grid-cols-5">
            {Object.entries(
              pipeline.data ?? {},
            ).map(([name, stage]) => {
              const complete =
                stage.status === "completed";

              const provisional =
                stage.status ===
                "completed_provisional";

              return (
                <div
                  key={name}
                  className="rounded-xl border border-slate-800 bg-slate-900/40 p-3"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs capitalize text-slate-400">
                      {name}
                    </span>

                    {complete ? (
                      <CheckCircle2
                        size={16}
                        className="text-teal-400"
                      />
                    ) : (
                      <AlertTriangle
                        size={15}
                        className={
                          provisional
                            ? "text-amber-300"
                            : "text-slate-600"
                        }
                      />
                    )}
                  </div>

                  <p className="mt-3 text-xs font-medium">
                    {stage.status.replaceAll(
                      "_",
                      " ",
                    )}
                  </p>

                  {stage.blockers.length > 0 && (
                    <p
                      title={stage.blockers.join("\n")}
                      className="mt-2 truncate text-[11px] text-slate-500"
                    >
                      {stage.blockers[0]}
                    </p>
                  )}
                </div>
              );
            })}
          </div>

          {pipeline.isLoading && (
            <p className="text-sm text-slate-400">
              Loading pipeline status…
            </p>
          )}
        </div>
      )}

      {available && (
        <AnalyticsFilters
          value={filters}
          dimensions={dimensions.data}
          onChange={setFilters}
        />
      )}

      {!validDates && (
        <div className="panel p-4 text-sm text-amber-300">
          Historical start must precede
          or equal historical end.
        </div>
      )}

      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
        {metrics.map((item) => (
          <div
            key={item.label}
            className="panel p-5"
          >
            <div className="flex items-center justify-between">
              <p className="text-sm text-slate-400">
                {item.label}
              </p>

              <item.icon
                size={18}
                className="text-teal-400"
              />
            </div>

            <p className="mt-4 text-3xl font-semibold text-slate-100">
              {item.value}
            </p>

            <p className="mt-2 text-xs text-slate-500">
              {item.detail}
            </p>
          </div>
        ))}
      </div>

      {!available ? (
        <div className="panel flex min-h-80 flex-col items-center justify-center gap-4 p-8 text-center">
          <BarChart3
            size={46}
            className="text-slate-600"
          />

          <h2 className="font-semibold">
            Analytical data unavailable
          </h2>

          <p className="max-w-md text-sm leading-relaxed text-slate-400">
            Complete data cleaning and demand
            reconstruction to populate this dashboard.
            Unknown business metrics remain unavailable
            rather than being displayed as zero.
          </p>
        </div>
      ) : loading ? (
        <div className="panel p-10 text-center text-sm text-slate-400">
          Loading verified analytical artifacts…
        </div>
      ) : validDates ? (
        <>
          {summary?.status ===
            "completed_provisional" && (
            <div className="panel flex items-center gap-3 p-4 text-sm text-amber-300">
              <AlertTriangle size={18} />

              Historical demand reconstruction
              remains provisional.
            </div>
          )}

          <div className="panel p-5">
            <div className="mb-5">
              <h2 className="font-semibold">
                Historical demand & forecast outlook
              </h2>

              <p className="mt-1 text-xs text-slate-400">
                Monthly observed and reconstructed
                demand with available future forecasts.
              </p>
            </div>

            <DemandTimeline
              history={history}
              forecast={outlook?.items ?? []}
              provisional={outlook?.provisional}
            />

            {outlook?.available === false && (
              <p className="mt-3 text-xs text-slate-500">
                Future outlook: {outlook.reason}
              </p>
            )}
          </div>

          <div className="grid gap-4 lg:grid-cols-2">
            <ContributionChart
              title="Product family contribution"
              data={
                queries.families.data?.items ?? []
              }
            />

            <ContributionChart
              title="Regional contribution"
              data={
                queries.regions.data?.items ?? []
              }
            />
          </div>

          <div className="grid gap-4 xl:grid-cols-2">
            <div className="panel p-5">
              <h2 className="font-semibold">
                Demand seasonality
              </h2>

              <p className="mt-1 text-xs text-slate-400">
                Average monthly demand from
                complete observed totals.
              </p>

              <div className="mt-5 h-72">
                <ResponsiveContainer
                  width="100%"
                  height="100%"
                >
                  <BarChart data={seasonality}>
                    <CartesianGrid
                      vertical={false}
                      stroke="#233147"
                      strokeDasharray="3 4"
                    />

                    <XAxis
                      dataKey="month"
                      stroke="#94a3b8"
                      tick={{ fontSize: 11 }}
                    />

                    <YAxis
                      stroke="#94a3b8"
                      tick={{ fontSize: 11 }}
                    />

                    <Tooltip
                      contentStyle={TOOLTIP_STYLE}
                    />

                    <Bar
                      name="Average demand"
                      dataKey="average_monthly_demand"
                      fill="#2dd4bf"
                      radius={[5, 5, 0, 0]}
                      maxBarSize={32}
                    />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="panel p-5">
              <h2 className="font-semibold">
                Year-over-year growth
              </h2>

              <p className="mt-1 text-xs text-slate-400">
                Matched SKU-region observations
                compared with the previous year.
              </p>

              <div className="mt-5 h-72">
                <ResponsiveContainer
                  width="100%"
                  height="100%"
                >
                  <LineChart
                    data={growth.map((row) => ({
                      ...row,

                      month: row.Date.slice(
                        0,
                        7,
                      ),
                    }))}
                  >
                    <CartesianGrid
                      vertical={false}
                      stroke="#233147"
                      strokeDasharray="3 4"
                    />

                    <XAxis
                      dataKey="month"
                      stroke="#94a3b8"
                      tick={{ fontSize: 11 }}
                      minTickGap={40}
                    />

                    <YAxis
                      stroke="#94a3b8"
                      tick={{ fontSize: 11 }}
                      unit="%"
                    />

                    <Tooltip
                      contentStyle={TOOLTIP_STYLE}
                    />

                    <ReferenceLine
                      y={0}
                      stroke="#64748b"
                    />

                    <Line
                      name="YoY growth %"
                      type="linear"
                      dataKey="yoy_growth_pct"
                      stroke="#60a5fa"
                      strokeWidth={2}
                      dot={false}
                      connectNulls={false}
                    />
                  </LineChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {mode === "explorer" && (
            <div className="panel overflow-hidden">
              <div className="border-b border-slate-800 p-5">
                <h2 className="font-semibold">
                  Monthly demand records
                </h2>

                <p className="mt-1 text-xs text-slate-400">
                  Observation coverage and
                  reconstruction adjustments.
                </p>
              </div>

              <div className="max-h-[550px] overflow-auto">
                <table className="w-full text-left text-sm">
                  <thead className="sticky top-0 bg-slate-900 text-xs text-slate-400">
                    <tr>
                      {[
                        "Month",
                        "Observed units",
                        "Known demand",
                        "Complete demand",
                        "Adjustment",
                        "Unknown rows",
                        "Coverage",
                      ].map((label) => (
                        <th
                          key={label}
                          className="whitespace-nowrap p-4 font-medium"
                        >
                          {label}
                        </th>
                      ))}
                    </tr>
                  </thead>

                  <tbody>
                    {history.map((row) => (
                      <tr
                        key={row.Date}
                        className="border-t border-slate-800 hover:bg-slate-800/30"
                      >
                        <td className="p-4">
                          {row.Date.slice(0, 7)}
                        </td>

                        <td className="p-4">
                          {format(row.observed_units)}
                        </td>

                        <td className="p-4">
                          {format(
                            row.demand_known_units,
                          )}
                        </td>

                        <td className="p-4 text-teal-400">
                          {format(row.demand_units)}
                        </td>

                        <td className="p-4">
                          {format(
                            row.adjustment_units,
                          )}
                        </td>

                        <td className="p-4 text-amber-300">
                          {row.unknown_rows}
                        </td>

                        <td className="p-4">
                          {percent(
                            row.observations
                              ? row.known_rows /
                                row.observations
                              : null,
                            100,
                          )}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      ) : null}
    </div>
  );
}
