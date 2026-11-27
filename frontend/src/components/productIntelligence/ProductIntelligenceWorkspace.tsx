
import { useState } from "react";

import {
  Link,
  useSearchParams,
} from "react-router-dom";

import {
  Activity,
  PackageX,
  AlertTriangle,
  RefreshCw,
  Play,
  ShieldCheck,
  Database,
  FolderOpen,
  GitCompare,
  Clock,
} from "lucide-react";

import DistributionChart from
  "./DistributionChart";

import ProductReportTable from
  "./ProductReportTable";

import StockoutRecoveryChart from
  "./StockoutRecoveryChart";

import {
  useProductStatus,
  useRunProductIntelligence,
  useProductManifest,
  useProductSummary,
  useProductDimensions,
  useProductReport,
} from "../../hooks/useProductIntelligence";

import type {
  ProductMode,
  ProductSummary,
  ReportColumn,
  LifecycleReport,
  StockoutReport,
} from "../../types/productIntelligence";

import ProductTransitionChart from
  "./ProductTransitionChart";

import LifecycleExposureChart from
  "./LifecycleExposureChart";

const PAGE_SIZE = 50;

type ReportName =
  | LifecycleReport
  | StockoutReport;

interface ReportDefinition {
  name: ReportName;
  label: string;

  artifact: string;

  columns: ReportColumn[];

  sku?: boolean;
  region?: boolean;
  priority?: boolean;
  category?: boolean;
}

const LIFECYCLE_REPORTS: ReportDefinition[] = [
  {
    name: "products",
    label: "Product master",
    artifact: "lifecycle/products.parquet",
    sku: true,

    columns: [
      { key: "SKU_ID", label: "SKU" },

      {
        key: "Product_Family",
        label: "Family",
      },

      {
        key: "lifecycle_stage",
        label: "Trusted stage",
        format: "status",
      },

      {
        key: "reported_lifecycle_stage",
        label: "Reported stage",
        format: "status",
      },

      {
        key: "launch_date",
        label: "Launch",
        format: "date",
      },

      {
        key: "eol_date",
        label: "EOL",
        format: "date",
      },

      {
        key: "lifecycle_age_months",
        label: "Age (months)",
      },

      {
        key: "lifecycle_months_to_eol",
        label: "Months to EOL",
      },

      {
        key: "metadata_status",
        label: "Evidence",
        format: "status",
      },

      {
        key: "master_metadata_verified",
        label: "Verified",
      },
    ],
  },

  {
    name: "portfolio",
    label: "Demand behavior",
    artifact: "lifecycle/portfolio.parquet",
    sku: true,
    region: true,

    columns: [
      { key: "SKU_ID", label: "SKU" },
      { key: "Region", label: "Region" },

      {
        key: "lifecycle_stage",
        label: "Lifecycle",
        format: "status",
      },

      {
        key: "demand_behavior",
        label: "Demand behavior",
        format: "status",
      },

      {
        key: "recent_comparable_units",
        label: "Recent units",
      },

      {
        key: "prior_comparable_units",
        label: "Prior-year units",
      },

      {
        key: "yoy_growth_pct",
        label: "YoY change",
        format: "percent",
      },

      {
        key: "comparison_coverage",
        label: "Paired coverage",
        format: "ratio",
      },

      {
        key: "confirmed_stockout_rows",
        label: "Confirmed stockouts",
      },
    ],
  },

  {
    name: "transitions",
    label: "Product transitions",
    artifact: "lifecycle/transitions.parquet",
    region: true,

    columns: [
      {
        key: "Predecessor_SKU",
        label: "Predecessor",
      },

      {
        key: "Successor_SKU",
        label: "Successor",
      },

      { key: "Region", label: "Region" },

      {
        key: "predecessor_demand",
        label: "Predecessor units",
      },

      {
        key: "successor_demand",
        label: "Successor units",
      },

      {
        key: "successor_share_pct",
        label: "Successor share",
        format: "percent",
      },

      {
        key: "comparable_months",
        label: "Comparable months",
      },

      {
        key: "relationship_verified",
        label: "Verified relationship",
      },

      {
        key: "transition_status",
        label: "Status",
        format: "status",
      },
    ],
  },

  {
    name: "exposure",
    label: "Forecast exposure",
    artifact: "lifecycle/forecast_exposure.parquet",
    sku: true,
    region: true,

    columns: [
      { key: "SKU_ID", label: "SKU" },
      { key: "Region", label: "Region" },

      {
        key: "complete_forecast_units",
        label: "Total future units",
      },

      {
        key: "near_term_forecast_units",
        label: "Near-term units",
      },

      {
        key: "post_eol_forecast_units",
        label: "Post-EOL units",
      },

      {
        key: "prelaunch_forecast_units",
        label: "Prelaunch units",
      },

      {
        key: "forecast_coverage",
        label: "Coverage",
        format: "ratio",
      },

      {
        key: "master_metadata_verified",
        label: "Verified lifecycle",
      },

      {
        key: "review_signals",
        label: "Review signals",
      },
    ],
  },

  {
    name: "coldstart",
    label: "Cold-start evidence",
    artifact: "lifecycle/coldstart_evidence.parquet",
    sku: true,
    region: true,

    columns: [
      { key: "SKU_ID", label: "SKU" },
      { key: "Region", label: "Region" },

      {
        key: "coldstart_status",
        label: "Evidence status",
        format: "status",
      },

      {
        key: "history_observations_12m",
        label: "History observations",
      },

      {
        key: "Predecessor_SKU",
        label: "Predecessor",
      },

      {
        key: "predecessor_mean_units",
        label: "Predecessor mean",
      },

      {
        key: "family_region_peer_coverage",
        label: "Peer coverage",
        format: "ratio",
      },

      {
        key: "coldstart_candidate_rows",
        label: "Candidate rows",
      },

      {
        key: "coldstart_selected_rows",
        label: "Selected rows",
      },
    ],
  },

  {
    name: "review",
    label: "Review queue",
    artifact: "lifecycle/review_queue.parquet",
    sku: true,
    region: true,
    priority: true,

    columns: [
      { key: "SKU_ID", label: "SKU" },
      { key: "Region", label: "Region" },

      {
        key: "priority",
        label: "Priority",
        format: "status",
      },

      {
        key: "signal",
        label: "Signal",
        format: "status",
      },

      {
        key: "recommended_review",
        label: "Recommended review",
      },
    ],
  },
];

const STOCKOUT_REPORTS: ReportDefinition[] = [
  {
    name: "monthly",
    label: "Monthly recovery",
    artifact: "stockouts/monthly.parquet",

    columns: [
      {
        key: "Date",
        label: "Month",
        format: "date",
      },

      {
        key: "observed_comparable_units",
        label: "Observed units",
      },

      {
        key: "unconstrained_comparable_units",
        label: "Unconstrained units",
      },

      {
        key: "net_demand_adjustment",
        label: "Net adjustment",
      },

      {
        key: "confirmed_stockout_rows",
        label: "Confirmed stockouts",
      },

      {
        key: "no_accounting_evidence_rows",
        label: "Without evidence",
      },

      {
        key: "demand_coverage",
        label: "Demand coverage",
        format: "ratio",
      },
    ],
  },

  {
    name: "series",
    label: "Regional exposure",
    artifact: "stockouts/series.parquet",
    sku: true,
    region: true,

    columns: [
      { key: "SKU_ID", label: "SKU" },
      { key: "Region", label: "Region" },

      {
        key: "confirmed_stockout_rows",
        label: "Confirmed stockouts",
      },

      {
        key: "unconfirmed_stockout_rows",
        label: "Unconfirmed signals",
      },

      {
        key: "invalid_accounting_rows",
        label: "Invalid accounting",
      },

      {
        key: "accounting_net_adjustment",
        label: "Accounting adjustment",
      },

      {
        key: "accounting_lost_sales_units",
        label: "Known lost sales",
      },

      {
        key: "accounting_backordered_units",
        label: "Known backorders",
      },

      {
        key: "demand_coverage",
        label: "Demand coverage",
        format: "ratio",
      },
    ],
  },

  {
    name: "records",
    label: "Detailed records",
    artifact: "stockouts/records.parquet",
    sku: true,
    region: true,
    category: true,

    columns: [
      { key: "Date", label: "Month", format: "date" },
      { key: "SKU_ID", label: "SKU" },
      { key: "Region", label: "Region" },

      {
        key: "stockout_category",
        label: "Evidence category",
        format: "status",
      },

      {
        key: "Units_Observed",
        label: "Observed units",
      },

      {
        key: "Demand_Unconstrained",
        label: "Unconstrained demand",
      },

      {
        key: "Demand_Adjustment",
        label: "Net adjustment",
      },

      {
        key: "stockout_lost_sales",
        label: "Lost sales",
      },

      {
        key: "stockout_backordered",
        label: "Backorders",
      },

      {
        key: "stockout_carried_in",
        label: "Carried-in backlog",
      },

      {
        key: "demand_method",
        label: "Reconstruction method",
        format: "status",
      },
    ],
  },

  {
    name: "review",
    label: "Accounting review",
    artifact: "stockouts/review.parquet",
    sku: true,
    region: true,
    category: true,

    columns: [
      { key: "Date", label: "Month", format: "date" },
      { key: "SKU_ID", label: "SKU" },
      { key: "Region", label: "Region" },

      {
        key: "stockout_category",
        label: "Evidence category",
        format: "status",
      },

      {
        key: "stockout_accounting_status",
        label: "Accounting status",
        format: "status",
      },

      {
        key: "Demand_Adjustment",
        label: "Demand adjustment",
      },

      {
        key: "requested_demand",
        label: "Requested demand",
      },

      {
        key: "final_anomaly",
        label: "Anomaly",
      },
    ],
  },
];

function format(
  value: number | null | undefined,
  percent = false,
) {
  if (value === null || value === undefined) {
    return "—";
  }

  return (
    (percent ? value * 100 : value)
      .toLocaleString(undefined, {
        maximumFractionDigits: 2,
      })
    + (percent ? "%" : "")
  );
}

function errorMessage(
  error: unknown,
): string | undefined {
  if (!error) {
    return undefined;
  }

  return error instanceof Error
    ? error.message
    : String(error);
}

function validId(value: string) {
  return /^[a-f0-9]{32}$/i.test(value);
}

function Metrics({
  mode,
  summary,
}: {
  mode: ProductMode;
  summary: ProductSummary;
}) {
  const lifecycle = summary.lifecycle;
  const stockouts = summary.stockouts;

  const accountingCoverage =
    stockouts.active_rows > 0
      ? stockouts.valid_accounting_rows /
        stockouts.active_rows
      : null;

  const values =
    mode === "lifecycle"

      ? [
          {
            title: "Portfolio products",

            value: format(
              lifecycle.master_products,
            ),

            detail: "Distinct product master SKUs",
          },

          {
            title: "Verified launches",

            value: format(
              lifecycle.lifecycle_counts.launch ?? 0,
            ),

            detail: "Contract-confirmed status",
          },

          {
            title: "Approaching EOL",

            value: format(
              lifecycle.lifecycle_counts
                .approaching_eol ?? 0,
            ),

            detail: "Verified lifecycle boundaries",
          },

          {
            title: "High-priority signals",

            value: format(
              summary.review.priority_counts.high ?? 0,
            ),

            detail: "Planner review required",
          },

          {
            title: "Declining series",

            value: format(
              lifecycle.demand_behavior_counts
                .decline ?? 0,
            ),

            detail: "Seasonal demand comparison",
          },

          {
            title: "Verified master products",

            value: format(
              lifecycle.verified_master_products,
            ),

            detail: "Trusted lifecycle evidence",
          },
        ]

      : [
          {
            title: "Active observations",

            value: format(
              stockouts.active_rows,
            ),

            detail: "Excludes structural periods",
          },

          {
            title: "Demand coverage",

            value: format(
              stockouts.demand_coverage,
              true,
            ),

            detail: "Known reconstructed demand",
          },

          {
            title: "Valid accounting coverage",

            value: format(
              accountingCoverage,
              true,
            ),

            detail: "Valid accounting / active records",
          },

          {
            title: "Confirmed stockout records",

            value: format(
              stockouts.confirmed_stockout_rows,
            ),

            detail: "Confirmed recorded evidence",
          },

          {
            title: "Known lost sales",

            value: format(
              stockouts.accounting_lost_sales_units,
            ),

            detail: "Accounting subset only",
          },

          {
            title: "Net accounting adjustment",

            value: format(
              stockouts.accounting_net_adjustment,
            ),

            detail: "Signed reconstructed units",
          },
        ];

  return (
    <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
      {values.map((item) => (
        <div
          key={item.title}
          className="panel p-5"
        >
          <p className="text-sm text-slate-400">
            {item.title}
          </p>

          <p className="mt-4 text-2xl font-semibold">
            {item.value}
          </p>

          <p className="mt-2 text-xs text-slate-500">
            {item.detail}
          </p>
        </div>
      ))}
    </div>
  );
}

function ForecastEvidence({
  summary,
}: {
  summary: ProductSummary;
}) {
  const exposure = summary.forecast_exposure;
  const cold = summary.coldstart_evidence;

  return (
    <div className="grid gap-4 xl:grid-cols-2">
      <section className="panel space-y-4 p-5">
        <h2 className="font-semibold">
          Future demand exposure
        </h2>

        {exposure ? (
          <>
            {[
              [
                "Complete represented forecast",
                format(exposure.complete_forecast_units),
              ],
              [
                "Known forecast units",
                format(exposure.known_forecast_units),
              ],
              [
                "Verified post-EOL exposure",
                format(exposure.complete_post_eol_units),
              ],
              [
                "Evaluable EOL series",
                format(exposure.post_eol_evaluable_series),
              ],
              [
                "Positive post-EOL series",
                format(exposure.positive_post_eol_series),
              ],
              [
                "Forecast coverage",
                format(exposure.forecast_coverage, true),
              ],
            ].map(([label, value]) => (
              <div
                key={label}
                className="flex justify-between gap-3 border-b border-slate-800 pb-3 text-sm"
              >
                <span className="text-slate-400">
                  {label}
                </span>

                <span className="font-medium">
                  {value}
                </span>
              </div>
            ))}

            <p className="text-xs text-slate-500">
              Represented forecast keys only.
              Positive demand after EOL triggers
              review rather than forecast suppression.
            </p>
          </>
        ) : (
          <p className="text-sm text-slate-400">
            {summary.forecast_status.reason ??
              "Forecast evidence unavailable"}
          </p>
        )}
      </section>

      {cold ? (
        <DistributionChart
          title="Cold-start evidence"
          data={cold.coldstart_status_counts}
          description="Evidence availability, not calibrated forecast confidence."
        />
      ) : (
        <section className="panel p-5">
          <h2 className="font-semibold">
            Cold-start evidence
          </h2>

          <p className="mt-4 text-sm text-slate-400">
            Compatible forecast evidence unavailable.
          </p>
        </section>
      )}
    </div>
  );
}

export default function ProductIntelligenceWorkspace({
  mode,
}: {
  mode: ProductMode;
}) {
  const [params, setParams] = useSearchParams();

  const status = useProductStatus();

  const run = useRunProductIntelligence();

  const [manualId, setManualId] = useState("");

  const [allowStale, setAllowStale] =
    useState(false);

  const [allowProvisional, setAllowProvisional] =
    useState(false);

  const [includeForecast, setIncludeForecast] =
    useState(true);

  const [sku, setSku] = useState("");

  const [region, setRegion] = useState("");

  const [priority, setPriority] = useState("");

  const [category, setCategory] = useState("");

  const [offset, setOffset] = useState(0);

  const reports =
    mode === "lifecycle"
      ? LIFECYCLE_REPORTS
      : STOCKOUT_REPORTS;

  const [selected, setSelected] =
    useState<ReportName>(
      mode === "lifecycle"
        ? "portfolio"
        : "monthly",
    );

  const definition =
    reports.find(
      (report) => report.name === selected,
    ) ?? reports[0];

  const pinnedId = params.get("run") ?? "";

  const runId =
    pinnedId ||
    status.data?.latest_report?.run_id ||
    "";

  const manifest = useProductManifest(
    runId,
  );

  const summaryQuery = useProductSummary(
    runId,
    allowStale,
  );

  const dimensions = useProductDimensions(
    runId,
    allowStale,
  );
  
  const summary = summaryQuery.isError
  ? undefined
  : summaryQuery.data?.summary;

  const latestId =
    status.data?.latest_report?.run_id;

  const lineageStale =
    summaryQuery.data?.lineage.current === false ||

    (
      latestId === runId &&
      status.data?.latest_report
        ?.lineage.current === false
    );

  const reportDisplayAllowed =
  !lineageStale || allowStale;

  const reportAvailable = Boolean(
    manifest.data?.artifacts[
      definition.artifact
    ],
  );

  const report = useProductReport(
    mode,
    definition.name,

    {
      run_id: runId,
      allow_stale: allowStale,
      limit: PAGE_SIZE,
      offset,

      ...(definition.sku && sku
        ? { sku }
        : {}),

      ...(definition.region && region
        ? { region }
        : {}),

      ...(definition.priority && priority
        ? { priority }
        : {}),

      ...(definition.category && category
        ? { category }
        : {}),
    },

    reportAvailable,
  );

  const monthly = useProductReport(
    "stockouts",
    "monthly",

    {
      run_id: runId,
      allow_stale: allowStale,
      limit: 500,
      offset: 0,
    },

    mode === "stockouts" &&
      Boolean(
        manifest.data?.artifacts[
          "stockouts/monthly.parquet"
        ],
      ),
  );

  const regions =
    sku && definition.sku

      ? Array.from(
          new Set(
            dimensions.data?.series
              .filter(
                (item) =>
                  item.SKU_ID === sku,
              )
              .map(
                (item) => item.Region,
              ) ?? [],
          ),
        ).sort()

      : dimensions.data?.regions ?? [];

  function resetFilters() {
    setSku("");
    setRegion("");
    setPriority("");
    setCategory("");
    setOffset(0);
  }

  function pin(id: string) {
    const next = new URLSearchParams(params);

    if (id) {
      next.set("run", id);
    } else {
      next.delete("run");
    }

    setParams(next);
    setAllowStale(false);
    resetFilters();
  }

  function execute() {
    if (
      !status.data?.historical_available ||
      !allowProvisional ||
      run.isPending
    ) {
      return;
    }

    run.mutate(
      {
        allow_provisional: allowProvisional,

        include_forecast: includeForecast,

        demand_run_id:
          status.data.demand_run_id ??
          undefined,
      },

      {
        onSuccess: (result) => {
          pin(result.run_id);
        },
      },
    );
  }

  async function refresh() {
    await Promise.all([
      status.refetch(),

      ...(runId
        ? [
            manifest.refetch(),
            summaryQuery.refetch(),
            dimensions.refetch(),

            ...(reportAvailable
              ? [report.refetch()]
              : []),

            ...(mode === "stockouts" &&
              manifest.data?.artifacts[
                "stockouts/monthly.parquet"
              ]
              ? [monthly.refetch()]
              : []),
          ]
        : []),
    ]);
  }

  const errors = Array.from(
    new Set(
      [
        status.error,
        run.error,
        manifest.error,
        summaryQuery.error,
        dimensions.error,
      ]
        .map(errorMessage)
        .filter(
          (value): value is string =>
            Boolean(value),
        ),
    ),
  );

  const Icon =
    mode === "lifecycle"
      ? Activity
      : PackageX;

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-teal-400">
            Celeris / Product & Supply Intelligence
          </p>

          <h1 className="mt-2 text-2xl font-semibold">
            {mode === "lifecycle"
              ? "Product Lifecycle Intelligence"
              : "Stockout Intelligence"}
          </h1>

          <p className="mt-2 text-sm text-slate-400">
            {mode === "lifecycle"

              ? "Product evolution, seasonal demand behavior and lifecycle exposure."

              : "Demand reconstruction, accounting evidence and supply constraints."}
          </p>
        </div>

        <div className="flex gap-2">
          <Link
            to={{
              pathname:
                mode === "lifecycle"
                  ? "/stockouts"
                  : "/lifecycle",

              search: runId
                ? new URLSearchParams({
                    run: runId,
                  }).toString()
                : "",
            }}
            className="flex items-center gap-2 rounded-xl border border-slate-700 px-3 py-2 text-sm"
          >
            <GitCompare size={16} />

            {mode === "lifecycle"
              ? "Stockouts"
              : "Lifecycle"}
          </Link>

          <button
            type="button"
            onClick={() => void refresh()}
            className="flex items-center gap-2 rounded-xl border border-slate-700 px-3 py-2 text-sm"
          >
            <RefreshCw
              size={16}
              className={
                status.isFetching ||
                summaryQuery.isFetching
                  ? "animate-spin"
                  : ""
              }
            />

            Refresh
          </button>
        </div>
      </header>

      {errors.map((message) => (
        <div
          key={message}
          className="panel flex items-start gap-3 p-4 text-sm text-amber-300"
        >
          <AlertTriangle
            size={18}
            className="shrink-0"
          />

          {message}
        </div>
      ))}

      <section className="panel space-y-5 p-5">
        <div className="flex items-center gap-3">
          <Database
            size={20}
            className="text-teal-400"
          />

          <h2 className="font-semibold">
            Analytical execution
          </h2>
        </div>

        <div className="grid gap-3 sm:grid-cols-2">
          <div className="rounded-lg bg-slate-900/60 p-3">
            <p className="text-xs text-slate-400">
              Historical source manifests
            </p>

            <p className="mt-2 text-sm">
              {status.isLoading

                ? "Checking…"

                : status.data
                    ?.historical_available

                ? "Compatible manifests available"

                : "Unavailable"}
            </p>
          </div>

          <div className="rounded-lg bg-slate-900/60 p-3">
            <p className="text-xs text-slate-400">
              Forecast enrichment
            </p>

            <p className="mt-2 text-sm">
              {status.isLoading

                ? "Checking…"

                : status.data
                    ?.forecast_manifest_available

                ? "Forecast manifest available"

                : "Optional — unavailable"}
            </p>
          </div>
        </div>

        {status.data?.blockers.map(
          (blocker) => (
            <p
              key={blocker}
              className="text-sm text-amber-300"
            >
              {blocker}
            </p>
          ),
        )}

        <label className="flex items-center gap-2 text-sm text-slate-300">
          <input
            type="checkbox"
            checked={includeForecast}
            disabled={run.isPending}
            onChange={(event) =>
              setIncludeForecast(
                event.target.checked,
              )
            }
            className="accent-teal-400"
          />

          Include compatible forecast evidence
        </label>

        <label className="flex items-center gap-2 text-sm text-amber-300">
          <input
            type="checkbox"
            checked={allowProvisional}
            disabled={run.isPending}
            onChange={(event) =>
              setAllowProvisional(
                event.target.checked,
              )
            }
            className="accent-teal-400"
          />

          Authorize provisional analytical execution
        </label>

        <button
          type="button"
          disabled={
            run.isPending ||
            !allowProvisional ||
            !status.data?.historical_available
          }
          onClick={execute}
          className="flex items-center gap-2 rounded-xl bg-teal-500 px-4 py-3 text-sm font-semibold text-slate-950 disabled:opacity-40"
        >
          <Play size={16} />

          {run.isPending
            ? "Generating analytical reports…"
            : "Generate analytical report"}
        </button>

        <p className="text-xs leading-relaxed text-slate-500">
          Both dashboards use the same analytical
          execution. Manifest availability is not
          equivalent to verified artifact integrity.
        </p>
      </section>

      <section className="panel space-y-4 p-5">
        <h2 className="font-semibold">
          Analytical report selection
        </h2>

        <div className="flex flex-wrap gap-3">
          <input
            value={manualId}
            aria-label="Saved report identifier"
            onChange={(event) =>
              setManualId(event.target.value)
            }
            placeholder="Saved analytical run ID"
            className="filter-input min-w-0 flex-1"
          />

          <button
            type="button"
            disabled={
              !validId(manualId.trim()) ||
              run.isPending
            }
            onClick={() =>
              pin(manualId.trim().toLowerCase())
            }
            className="flex items-center gap-2 rounded-lg border border-slate-700 px-4 py-2 text-sm disabled:opacity-40"
          >
            <FolderOpen size={16} />
            Load report
          </button>

          <button
            type="button"
            disabled={
              !latestId || run.isPending
            }
            onClick={() => pin(latestId ?? "")}
            className="rounded-lg border border-slate-700 px-4 py-2 text-sm disabled:opacity-40"
          >
            Latest report
          </button>
        </div>

        {runId && (
          <>
            <p className="break-all font-mono text-xs text-slate-400">
              Run: {runId}
            </p>

            <label className="flex items-center gap-2 text-sm text-slate-400">
              <input
                type="checkbox"
                checked={allowStale}
                onChange={(event) => {
                  setAllowStale(
                    event.target.checked,
                  );

                  setOffset(0);
                }}
                className="accent-teal-400"
              />

              Allow historical stale report inspection
            </label>
          </>
        )}
      </section>

      {!runId && (
        <section className="panel flex min-h-64 flex-col items-center justify-center gap-4 p-8 text-center">
          <Icon
            size={42}
            className="text-slate-600"
          />

          <h2 className="font-semibold">
            No analytical report available
          </h2>

          <p className="max-w-md text-sm text-slate-400">
            Complete the upstream data workstreams
            and generate a product intelligence report,
            or retrieve a previously saved analytical run.
          </p>

          <Link
            to="/data-health"
            className="text-sm text-teal-400"
          >
            Open Data Health
          </Link>
        </section>
      )}

      {runId && !summary && summaryQuery.isLoading && (
        <section className="panel p-8 text-center text-sm text-slate-400">
          Loading verified analytical summary…
        </section>
      )}

        {lineageStale && !allowStale && (
    <section className="panel space-y-3 p-6">
      <h2 className="font-semibold text-amber-300">
        Analytical report is stale
      </h2>

      <p className="text-sm text-slate-400">
        Upstream analytical runs have changed.
        Generate a new report or explicitly authorize
        historical report inspection.
      </p>
    </section>
  )}

      {summary && reportDisplayAllowed && (
        <>
          <section className="panel space-y-3 p-5">
            <div className="flex flex-wrap items-center gap-3">
              <ShieldCheck
                size={20}
                className="text-teal-400"
              />

              <h2 className="font-semibold">
                Report provenance
              </h2>

              <span className="rounded-full bg-slate-800 px-3 py-1 text-xs text-slate-300">
                {summary.provenance.provisional
                  ? "Provisional analytics"
                  : "Non-provisional source run"}
              </span>
            </div>

            <p className="flex items-center gap-2 text-sm text-slate-400">
              <Clock size={15} />

              As of {summaryQuery.data?.as_of}
            </p>

            {Object.entries(summary.provenance)
              .filter(
                ([key, value]) =>
                  key.endsWith("_run_id") &&
                  value,
              )
              .map(([key, value]) => (
                <div
                  key={key}
                  className="break-all text-xs text-slate-400"
                >
                  {key.replaceAll("_", " ")}
                  {": "}
                  <span className="font-mono">
                    {String(value)}
                  </span>
                </div>
              ))}

            {lineageStale && (
              <p className="text-sm text-amber-300">
                This report references older upstream
                analytical runs.
              </p>
            )}

            {manifest.data?.warnings.map(
              (warning) => (
                <p
                  key={warning}
                  className="text-xs text-amber-300"
                >
                  {warning}
                </p>
              ),
            )}
          </section>

          <Metrics
            mode={mode}
            summary={summary}
          />

          {mode === "lifecycle" ? (
            <>
              <div className="grid gap-4 xl:grid-cols-2">
                <DistributionChart
                  title="Verified lifecycle stages"
                  data={
                    summary.lifecycle.lifecycle_counts
                  }
                  description="Product-level classifications, including unknown metadata."
                />

                <DistributionChart
                  title="Regional demand behavior"
                  data={
                    summary.lifecycle.demand_behavior_counts
                  }
                  description="Seasonally matched SKU-region observations."
                />
              </div>

              <ForecastEvidence
                summary={summary}
              />

              <DistributionChart
                title="Operational review priorities"
                data={
                  summary.review.priority_counts
                }
                description="Planner review signals, not calibrated risk probabilities."
              />
            </>
          ) : (
            <>
              <StockoutRecoveryChart
                rows={monthly.data?.items ?? []}
                loading={monthly.isFetching}
                error={errorMessage(monthly.error)}
              />

              {(monthly.data?.total ?? 0) > 500 && (
                <p className="text-xs text-amber-300">
                  Chart displays the first 500 monthly
                  records. The complete monthly report
                  remains available through pagination.
                </p>
              )}

              <div className="grid gap-4 xl:grid-cols-2">
                <DistributionChart
                  title="Stockout evidence distribution"
                  data={
                    summary.stockouts.category_counts
                  }
                  description="Includes structural and unverified records."
                />

                <section className="panel space-y-4 p-5">
                  <h2 className="font-semibold">
                    Demand accounting breakdown
                  </h2>

                  {[
                    [
                      "Comparable observed demand",
                      summary.stockouts
                        .observed_comparable_units,
                    ],

                    [
                      "Comparable unconstrained demand",
                      summary.stockouts
                        .unconstrained_comparable_units,
                    ],

                    [
                      "Positive accounting adjustments",
                      summary.stockouts
                        .positive_accounting_adjustments,
                    ],

                    [
                      "Negative accounting adjustments",
                      summary.stockouts
                        .negative_accounting_adjustments,
                    ],

                    [
                      "Known lost sales",
                      summary.stockouts
                        .accounting_lost_sales_units,
                    ],

                    [
                      "Known backordered units",
                      summary.stockouts
                        .accounting_backordered_units,
                    ],

                    [
                      "Known carried-in backlog",
                      summary.stockouts
                        .accounting_carried_in_units,
                    ],
                  ].map(([label, value]) => (
                    <div
                      key={String(label)}
                      className="flex justify-between gap-3 border-b border-slate-800 pb-3 text-sm"
                    >
                      <span className="text-slate-400">
                        {label}
                      </span>

                      <span className="font-medium">
                        {format(value as number | null)}
                      </span>
                    </div>
                  ))}

                  <p className="text-xs text-slate-500">
                    Accounting quantities represent
                    available reconciled evidence.
                    Portfolio-wide lost-sales coverage
                    is not independently verified.
                  </p>
                </section>
              </div>
            </>
          )}

          <section className="panel space-y-4 p-5">
            <h2 className="font-semibold">
              Analytical report explorer
            </h2>

            <nav className="flex flex-wrap gap-2">
              {reports.map((item) => (
                <button
                  type="button"
                  key={item.name}
                  onClick={() => {
                    setSelected(item.name);
                    resetFilters();
                  }}
                  className={`rounded-lg border px-3 py-2 text-sm ${
                    definition.name === item.name

                      ? "border-teal-500/40 bg-teal-500/10 text-teal-400"

                      : "border-slate-700 text-slate-400"
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </nav>

            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
              {definition.sku && (
                <select
                  aria-label="SKU filter"
                  value={sku}
                  onChange={(event) => {
                    setSku(event.target.value);
                    setRegion("");
                    setOffset(0);
                  }}
                  className="filter-input w-full"
                >
                  <option value="">
                    All SKUs
                  </option>

                  {dimensions.data?.skus.map(
                    (item) => (
                      <option
                        key={item}
                        value={item}
                      >
                        {item}
                      </option>
                    ),
                  )}
                </select>
              )}

              {definition.region && (
                <select
                  aria-label="Region filter"
                  value={region}
                  onChange={(event) => {
                    setRegion(event.target.value);
                    setOffset(0);
                  }}
                  className="filter-input w-full"
                >
                  <option value="">
                    All regions
                  </option>

                  {regions.map((item) => (
                    <option
                      key={item}
                      value={item}
                    >
                      {item}
                    </option>
                  ))}
                </select>
              )}

              {definition.priority && (
                <select
                  aria-label="Priority filter"
                  value={priority}
                  onChange={(event) => {
                    setPriority(event.target.value);
                    setOffset(0);
                  }}
                  className="filter-input w-full"
                >
                  <option value="">
                    All priorities
                  </option>

                  {["high", "medium", "review"].map(
                    (item) => (
                      <option
                        key={item}
                        value={item}
                      >
                        {item}
                      </option>
                    ),
                  )}
                </select>
              )}

              {definition.category && (
                <select
                  aria-label="Evidence category"
                  value={category}
                  onChange={(event) => {
                    setCategory(event.target.value);
                    setOffset(0);
                  }}
                  className="filter-input w-full"
                >
                  <option value="">
                    All evidence categories
                  </option>

                  {Object.keys(
                    summary.stockouts.category_counts,
                  ).map((item) => (
                    <option
                      key={item}
                      value={item}
                    >
                      {item.replaceAll("_", " ")}
                    </option>
                  ))}
                </select>
              )}
            </div>

            <p className="text-xs text-slate-500">
              Explorer filters apply to the selected
              report table. Overview charts and KPI
              summaries remain portfolio-wide.
            </p>
          </section>


          {reportAvailable &&
            !report.isError &&
            !report.isFetching &&
            mode === "lifecycle" &&
            definition.name === "transitions" && (
              <ProductTransitionChart
                rows={report.data?.items ?? []}
              />
            )}

          {reportAvailable &&
            !report.isError &&
            !report.isFetching &&
            mode === "lifecycle" &&
            definition.name === "exposure" && (
              <LifecycleExposureChart
                rows={report.data?.items ?? []}
              />
            )}


          {!reportAvailable ? (
            <section className="panel p-8 text-center text-sm text-slate-400">
              {manifest.isLoading
                ? "Checking report availability…"
                : "This report was not generated or persisted for the selected analytical run."}
            </section>
          ) : (
            <ProductReportTable
              title={definition.label}
              columns={definition.columns}
              data={report.data}
              loading={report.isFetching}
              error={errorMessage(report.error)}
              offset={offset}
              limit={PAGE_SIZE}
              onPage={setOffset}
            />
          )}
        </>
      )}

      <footer className="rounded-xl border border-slate-800 p-4 text-xs leading-relaxed text-slate-500">
        Lifecycle classification and stockout analytics
        provide evidence-aware decision support.
        Demand share does not establish causal product
        migration. Missing stockout evidence does not
        prove an absence of supply constraints.
        Automatic lifecycle, forecast and inventory
        actions are disabled.
      </footer>
    </div>
  );
}
