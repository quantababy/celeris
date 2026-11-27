import { useState } from "react";

import {
  Link,
  useSearchParams,
} from "react-router-dom";

import {
  Plus,
  Play,
  RefreshCw,
  Warehouse,
  AlertTriangle,
  ShoppingCart,
  Wallet,
  PackageCheck,
  ChevronLeft,
  ChevronRight,
  FolderOpen,
} from "lucide-react";

import InventoryInputEditor from
  "../components/procurement/InventoryInputEditor";

import {
  createInventoryRecord,
} from "../utils/procurement";

import ProcurementPolicyChart from
  "../components/procurement/ProcurementPolicyChart";

import ProcurementComparisonChart from
  "../components/procurement/ProcurementComparisonChart";

import {
  useProcurementBaseline,
  useRunProcurement,
  useLoadProcurement,
  useProcurementReport,
  useAvailableScenarios,
} from "../hooks/useProcurement";

import type {
  DemandSourceKind,
  ProcurementRecord,
  ProcurementManifest,
  ProcurementRecommendation,
  ProcurementComparison,
  ProcurementPriority,
  ProcurementBaseline,
} from "../types/procurement";

const PAGE_SIZE = 25;
const MAX_UNITS = 2147483647;

type EditorRecord = {
  id: string;
  value: ProcurementRecord;
};

type Tab =
  | "inputs"
  | "recommendations"
  | "comparison";

function format(
  value: number | null | undefined,
  digits = 2,
) {
  return value == null
    ? "—"
    : value.toLocaleString(undefined, {
        maximumFractionDigits: digits,
      });
}

function signed(
  value: number | null | undefined,
) {
  return value == null
    ? "—"
    : `${value > 0 ? "+" : ""}${format(value)}`;
}

function titleCase(value: string) {
  return value
    .replaceAll("_", " ")
    .replace(/^./, (letter) =>
      letter.toUpperCase(),
    );
}

function validNumber(
  value: number,
  min: number,
  max: number,
  integer = true,
) {
  return (
    Number.isFinite(value) &&
    value >= min &&
    value <= max &&
    (!integer || Number.isInteger(value))
  );
}

function validId(value: string) {
  return /^[a-f0-9]{32}$/i.test(value);
}

function validRecord(
  record: ProcurementRecord,
  baseline: ProcurementBaseline,
) {
  const i = record.inventory;
  const s = record.supplier;
  const b = record.safety_stock;

  if (
    !baseline.series.some(
      (item) =>
        item.SKU_ID === i.sku &&
        item.Region === i.region,
    )
  ) {
    return false;
  }

  if (
    ![
      i.on_hand,
      i.on_order,
      i.backorders,
    ].every((value) =>
      validNumber(value, 0, MAX_UNITS),
    )
  ) {
    return false;
  }

  if (
    !validNumber(s.lead_time_days, 1, 365) ||
    !validNumber(s.review_days, 0, 180) ||
    !validNumber(
      s.minimum_order_quantity,
      0,
      MAX_UNITS,
    ) ||
    !validNumber(
      s.pack_size,
      1,
      MAX_UNITS,
    )
  ) {
    return false;
  }

  if (
    s.maximum_order_quantity !== null &&
    (
      !validNumber(
        s.maximum_order_quantity,
        1,
        MAX_UNITS,
      ) ||
      s.maximum_order_quantity <
        s.minimum_order_quantity
    )
  ) {
    return false;
  }

  if (
    (s.unit_cost === null) !==
    (s.currency === null)
  ) {
    return false;
  }

  if (
    s.unit_cost !== null &&
    (
      !validNumber(
        s.unit_cost,
        0,
        1e9,
        false,
      ) ||
      !/^[A-Z]{3}$/.test(s.currency ?? "")
    )
  ) {
    return false;
  }

  if (!b.evidence_reference.trim()) {
    return false;
  }

  if (b.method === "manual") {
    return validNumber(
      b.manual_units,
      0,
      MAX_UNITS,
    );
  }

  return (
    validNumber(
      b.service_level,
      0.5,
      0.999,
      false,
    ) &&
    validNumber(
      b.daily_error_std,
      0,
      MAX_UNITS,
      false,
    ) &&
    validNumber(
      b.error_observations,
      30,
      Number.MAX_SAFE_INTEGER,
    )
  );
}

function Priority({
  value,
}: {
  value: ProcurementPriority;
}) {
  const colors = {
    high:
      "bg-red-500/10 text-red-300",
    medium:
      "bg-amber-500/10 text-amber-300",
    review:
      "bg-violet-500/10 text-violet-300",
    normal:
      "bg-teal-500/10 text-teal-300",
    unclassified:
      "bg-slate-800 text-slate-400",
  };

  return (
    <span
      className={`inline-flex rounded-full px-2.5 py-1 text-xs ${colors[value]}`}
    >
      {titleCase(value)}
    </span>
  );
}

function Pagination({
  offset,
  total,
  onChange,
}: {
  offset: number;
  total: number;
  onChange: (offset: number) => void;
}) {
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-800 p-4">
      <p className="text-xs text-slate-400">
        {total === 0 ? 0 : offset + 1}
        {" – "}
        {Math.min(
          offset + PAGE_SIZE,
          total,
        )}
        {" of "}
        {total.toLocaleString()}
      </p>

      <div className="flex gap-2">
        <button
          type="button"
          aria-label="Previous page"
          disabled={offset === 0}
          onClick={() =>
            onChange(
              Math.max(0, offset - PAGE_SIZE),
            )
          }
          className="rounded-lg border border-slate-700 p-2 disabled:opacity-30"
        >
          <ChevronLeft size={16} />
        </button>

        <button
          type="button"
          aria-label="Next page"
          disabled={
            offset + PAGE_SIZE >= total
          }
          onClick={() =>
            onChange(offset + PAGE_SIZE)
          }
          className="rounded-lg border border-slate-700 p-2 disabled:opacity-30"
        >
          <ChevronRight size={16} />
        </button>
      </div>
    </div>
  );
}

export default function ProcurementIntelligence() {
  const [params] = useSearchParams();

  const baseline = useProcurementBaseline();
  const run = useRunProcurement();
  const load = useLoadProcurement();

  const initialKind =
    params.get("kind");

  const [sourceKind, setSourceKind] =
    useState<DemandSourceKind>(
      initialKind === "direct_scenario" ||
      initialKind === "macro_scenario"
        ? initialKind
        : "baseline",
    );

  const [scenarioId, setScenarioId] =
    useState(
      params.get("scenario") ?? "",
    );

  const [scenarioBaselineId] = useState(
    params.get("baseline") ?? "",
  );

  const [planName, setPlanName] =
    useState("Replenishment plan");

  const [planningDate, setPlanningDate] =
    useState("");

  const [inputReference, setInputReference] =
    useState("");

  const [allowProvisional, setAllowProvisional] =
    useState(false);

  const [compareBaseline, setCompareBaseline] =
    useState(true);

  const [records, setRecords] = useState<
    EditorRecord[]
  >([]);

  const [result, setResult] =
    useState<ProcurementManifest | null>(null);

  const [savedPlanId, setSavedPlanId] =
    useState("");

  const [tab, setTab] =
    useState<Tab>("inputs");

  const [priority, setPriority] =
    useState<ProcurementPriority | "all">(
      "all",
    );

  const [offset, setOffset] = useState(0);

  const [comparisonOffset, setComparisonOffset] =
    useState(0);

  const [selectedKey, setSelectedKey] =
    useState("");

  const dimensions = baseline.data;

  const availableScenarios =
    useAvailableScenarios(
      dimensions?.run_id ?? "",
      sourceKind !== "baseline",
    );

  const compatibleScenarios =
    availableScenarios.data?.items.filter(
      (item) =>
        item.kind === sourceKind &&
        item.baseline_run_id === dimensions?.run_id,
    ) ?? [];

  const planId = result?.plan_id ?? "";

  const recommendations =
    useProcurementReport<ProcurementRecommendation>(
      planId,
      "recommendations",
      PAGE_SIZE,
      offset,
      priority === "all"
        ? undefined
        : priority,
    );

  const comparisons =
    useProcurementReport<ProcurementComparison>(
      planId,
      "comparison",
      PAGE_SIZE,
      comparisonOffset,
      undefined,
      Boolean(result?.comparison_summary),
    );

  const summary = result?.summary;

  const recommendationRows =
    recommendations.data?.items ?? [];

  const selected =
    recommendationRows.find(
      (row) =>
        JSON.stringify([
          row.sku,
          row.region,
        ]) === selectedKey,
    ) ??
    recommendationRows[0] ??
    null;

  const baselineStale =
    Boolean(
      result &&
      (
        result.baseline_is_latest === false ||
        (
          dimensions &&
          result.source.baseline_run_id !==
            dimensions.run_id
        )
      ),
    );

  const linkedScenarioStale =
    sourceKind !== "baseline" &&
    Boolean(scenarioBaselineId) &&
    Boolean(dimensions) &&
    scenarioId === params.get("scenario") &&
    scenarioBaselineId !== dimensions?.run_id;

  const maximumDate = dimensions
    ? new Date(
        Date.UTC(
          Number(dimensions.end.slice(0, 4)),
          Number(dimensions.end.slice(5, 7)),
          0,
        ),
      )
        .toISOString()
        .slice(0, 10)
    : "";

  const keys = records.map(({ value }) =>
    JSON.stringify([
      value.inventory.sku,
      value.inventory.region,
    ]),
  );

  const duplicateRecords =
    new Set(keys).size !== keys.length;

  const validInputs = Boolean(
    dimensions &&
    records.length > 0 &&
    records.every(({ value }) =>
      value.inventory.as_of === planningDate &&
      validRecord(value, dimensions),
    ),
  );

  const canRun = Boolean(
    dimensions &&
    planName.trim() &&
    inputReference.trim() &&
    planningDate &&
    planningDate >= dimensions.start &&
    planningDate <= maximumDate &&
    validInputs &&
    !duplicateRecords &&
    !linkedScenarioStale &&
    !run.isPending &&
    !load.isPending &&
    (
      !dimensions.provisional ||
      allowProvisional
    ) &&
    (
      sourceKind === "baseline" ||
      validId(scenarioId.trim())
    ),
  );

  const errors = [
    baseline.error,
    run.error,
    load.error,
    recommendations.error,
    comparisons.error,
  ].filter(
    (error): error is Error =>
      error instanceof Error,
  );

  function addRecord() {
    if (
      !dimensions ||
      !planningDate ||
      records.length >= 1000
    ) {
      return;
    }

    setRecords((current) => [
      ...current,
      {
        id: crypto.randomUUID(),
        value: createInventoryRecord(
          planningDate,
        ),
      },
    ]);
  }

  function changeDate(date: string) {
    if (
      records.length > 0 &&
      date !== planningDate
    ) {
      const confirmed = window.confirm(
        "Changing the planning date will clear inventory " +
        "records because their quantities belong to " +
        "the previous snapshot. Continue?",
      );

      if (!confirmed) {
        return;
      }

      setRecords([]);
      setInputReference("");
    }

    setPlanningDate(date);
  }

  function acceptResult(
    manifest: ProcurementManifest,
  ) {
    setResult(manifest);
    setOffset(0);
    setComparisonOffset(0);
    setPriority("all");
    setSelectedKey("");
    setTab("recommendations");
  }

  function execute() {
    if (!dimensions || !canRun) {
      return;
    }

    run.mutate(
      {
        name: planName.trim(),

        planning_date: planningDate,

        source: {
          kind: sourceKind,

          baseline_run_id:
            dimensions.run_id,

          ...(sourceKind !== "baseline"
            ? {
                scenario_id:
                  scenarioId.trim(),
              }
            : {}),
        },

        records: records.map(
          ({ value }) => value,
        ),

        input_reference:
          inputReference.trim(),

        allow_provisional:
          allowProvisional,

        compare_with_baseline:
          sourceKind !== "baseline" &&
          compareBaseline,
      },
      {
        onSuccess: acceptResult,
      },
    );
  }

  function retrievePlan() {
    const id = savedPlanId.trim();

    if (
      !validId(id) ||
      run.isPending ||
      load.isPending
    ) {
      return;
    }

    load.mutate(
      id,
      {
        onSuccess: acceptResult,
      },
    );
  }

  const costs = Object.entries(
    summary?.known_estimated_cost_by_currency
      ?? {},
  );

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-teal-400">
            Celeris / Supply Chain Intelligence
          </p>

          <h1 className="mt-2 text-2xl font-semibold">
            Procurement Control Tower
          </h1>

          <p className="mt-1 text-sm text-slate-400">
            Inventory exposure, replenishment and purchasing analysis.
          </p>
        </div>

        <button
          type="button"
          onClick={() =>
            void baseline.refetch()
          }
          className="flex items-center gap-2 rounded-xl border border-slate-700 px-4 py-2 text-sm"
        >
          <RefreshCw
            size={15}
            className={
              baseline.isFetching
                ? "animate-spin"
                : ""
            }
          />

          Refresh baseline
        </button>
      </header>

      <div className="panel space-y-3 p-4">
        <p className="text-sm font-medium">
          Saved procurement plan
        </p>

        <div className="flex flex-wrap gap-3">
          <input
            aria-label="Saved procurement plan ID"
            value={savedPlanId}
            placeholder="Enter saved plan identifier"
            onChange={(event) =>
              setSavedPlanId(
                event.target.value,
              )
            }
            className="filter-input min-w-0 flex-1"
          />

          <button
            type="button"
            disabled={
              !validId(savedPlanId.trim()) ||
              load.isPending ||
              run.isPending
            }
            onClick={retrievePlan}
            className="flex items-center gap-2 rounded-lg border border-slate-700 px-4 py-2 text-sm disabled:opacity-40"
          >
            <FolderOpen size={16} />

            {load.isPending
              ? "Loading…"
              : "Load plan"}
          </button>
        </div>
      </div>

      {Array.from(
        new Set(
          errors.map(
            (error) => error.message,
          ),
        ),
      ).map((message) => (
        <div
          key={message}
          className="panel flex gap-3 p-4 text-sm text-amber-300"
        >
          <AlertTriangle
            size={17}
            className="shrink-0"
          />

          {message}
        </div>
      ))}

      {!dimensions && (
        <div className="panel flex min-h-52 flex-col items-center justify-center gap-3 p-6 text-center">
          <Warehouse
            size={42}
            className="text-slate-600"
          />

          <h2 className="font-semibold">
            {baseline.isLoading
              ? "Loading forecast baseline"
              : "Forecast baseline unavailable"}
          </h2>

          <p className="max-w-lg text-sm text-slate-400">
            A usable forecast is required for new
            procurement plans. Previously saved plans
            may still be retrieved by their identifiers.
          </p>

          <Link
            to="/forecast"
            className="text-sm text-teal-400"
          >
            Open Forecast Intelligence
          </Link>
        </div>
      )}

      {result && (
        <>
          <div className="panel space-y-2 p-5">
            <h2 className="font-semibold">
              {result.name}
            </h2>

            <p className="break-all font-mono text-xs text-slate-400">
              Plan ID: {result.plan_id}
            </p>

            <p className="text-xs text-slate-400">
              {result.planning_date}
              {" · "}
              {titleCase(result.source.kind)}
              {" · "}
              {format(result.duration_seconds)} seconds
            </p>

            <p className="text-xs text-slate-500">
              Saved results are independent of
              current unsaved input changes.
            </p>

            {baselineStale && (
              <p className="text-sm text-amber-300">
                This plan uses an earlier forecast baseline.
              </p>
            )}

            {result.warnings.map((warning) => (
              <p
                key={warning}
                className="text-xs text-amber-300"
              >
                {warning}
              </p>
            ))}
          </div>

          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[
              {
                label: "Recommended purchase",
                value: format(
                  summary?.complete_recommended_units,
                  0,
                ),
                detail:
                  "Complete plan total",
                icon: ShoppingCart,
              },
              {
                label: "Available recommendations",
                value: format(
                  summary?.available_recommendations,
                  0,
                ),
                detail:
                  `${summary?.unavailable_recommendations ?? 0} unavailable`,
                icon: PackageCheck,
              },
              {
                label: "High-priority records",
                value: format(
                  summary?.high_priority_records,
                  0,
                ),
                detail:
                  "Requires planner review",
                icon: AlertTriangle,
              },
              {
                label: "Additional purchase units",
                value: signed(
                  result.comparison_summary
                    ?.complete_delta_order_units,
                ),
                detail:
                  "Relative to baseline",
                icon: ShoppingCart,
              },
            ].map((item) => (
              <div
                key={item.label}
                className="panel p-5"
              >
                <div className="flex items-center justify-between gap-3">
                  <p className="text-sm text-slate-400">
                    {item.label}
                  </p>

                  <item.icon
                    size={18}
                    className="text-teal-400"
                  />
                </div>

                <p className="mt-4 text-2xl font-semibold">
                  {item.value}
                </p>

                <p className="mt-1 text-xs text-slate-500">
                  {item.detail}
                </p>
              </div>
            ))}
          </div>

          <div className="panel space-y-3 p-5">
            <div className="flex items-center gap-2">
              <Wallet
                size={18}
                className="text-teal-400"
              />

              <h2 className="font-semibold">
                Known estimated expenditure
              </h2>
            </div>

            {costs.length ? (
              <div className="grid gap-3 sm:grid-cols-3">
                {costs.map(
                  ([currency, value]) => (
                    <div
                      key={currency}
                      className="rounded-lg bg-slate-900/60 p-3"
                    >
                      <p className="text-xs text-slate-400">
                        {currency}
                      </p>

                      <p className="mt-2 text-xl font-semibold">
                        {format(value)}
                      </p>
                    </div>
                  ),
                )}
              </div>
            ) : (
              <p className="text-sm text-slate-400">
                No purchase costs supplied.
              </p>
            )}

            <p className="text-xs text-slate-500">
              {summary?.costed_records ?? 0}
              {" of "}
              {summary?.inventory_records ?? 0}
              {" records have estimated costs. "}
              Currencies are not combined.
            </p>
          </div>
        </>
      )}

      <nav className="flex flex-wrap gap-2">
        {(
          [
            ["inputs", "Inventory inputs"],
            [
              "recommendations",
              "Recommendations",
            ],
            ["comparison", "Scenario comparison"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            type="button"
            disabled={
              (
                key === "recommendations" &&
                !result
              ) ||
              (
                key === "comparison" &&
                !result?.comparison_summary
              )
            }
            onClick={() => setTab(key)}
            className={`rounded-xl border px-4 py-2 text-sm disabled:opacity-40 ${
              tab === key
                ? "border-teal-500/40 bg-teal-500/10 text-teal-400"
                : "border-slate-700 text-slate-400"
            }`}
          >
            {label}
          </button>
        ))}
      </nav>

      {tab === "inputs" && dimensions && (
        <>
          <section className="panel space-y-5 p-5">
            <h2 className="font-semibold">
              Planning configuration
            </h2>

            <div className="rounded-lg bg-slate-900/60 p-3">
              <p className="text-xs text-slate-400">
                Current baseline run
              </p>

              <p className="mt-2 break-all font-mono text-sm">
                {dimensions.run_id}
              </p>

              <p className="mt-2 text-xs text-slate-500">
                Origin: {dimensions.origin}
                {" · "}
                {dimensions.provisional
                  ? "Provisional forecast"
                  : "Production baseline"}
              </p>
            </div>

            <div className="grid gap-3 md:grid-cols-2">
              <label className="space-y-2">
                <span className="text-xs text-slate-400">
                  Plan name
                </span>

                <input
                  value={planName}
                  maxLength={120}
                  onChange={(event) =>
                    setPlanName(
                      event.target.value,
                    )
                  }
                  className="filter-input w-full"
                />
              </label>

              <label className="space-y-2">
                <span className="text-xs text-slate-400">
                  Inventory snapshot / planning date
                </span>

                <input
                  type="date"
                  min={dimensions.start}
                  max={maximumDate}
                  value={planningDate}
                  onChange={(event) =>
                    changeDate(
                      event.target.value,
                    )
                  }
                  className="filter-input w-full"
                />
              </label>
            </div>

            <label className="block space-y-2">
              <span className="text-xs text-slate-400">
                Demand source
              </span>

              <select
                value={sourceKind}
                onChange={(event) =>
                  setSourceKind(
                    event.target.value as DemandSourceKind,
                  )
                }
                className="filter-input w-full"
              >
                <option value="baseline">
                  Original baseline forecast
                </option>

                <option value="direct_scenario">
                  Saved direct demand scenario
                </option>

                <option value="macro_scenario">
                  Saved macroeconomic scenario
                </option>
              </select>
            </label>

            {sourceKind !== "baseline" && (
              <div className="space-y-3">
                <label className="block space-y-2">
                  <span className="text-xs text-slate-400">
                    Compatible saved scenarios
                  </span>

                  <select
                    value={
                      compatibleScenarios.some(
                        (item) => item.scenario_id === scenarioId,
                      ) ? scenarioId : ""
                    }
                    onChange={(event) =>
                      setScenarioId(event.target.value)
                    }
                    className="filter-input w-full"
                  >
                    <option value="">Select saved scenario</option>
                    {compatibleScenarios.map((item) => (
                      <option key={item.scenario_id} value={item.scenario_id}>
                        {item.name}
                        {" · "}
                        {item.demand_delta_pct === null
                          ? "Impact unavailable"
                          : `${item.demand_delta_pct.toFixed(2)}% demand impact`}
                      </option>
                    ))}
                  </select>
                </label>

                {availableScenarios.isFetching && (
                  <p className="text-xs text-slate-400">
                    Loading compatible scenarios…
                  </p>
                )}

                {availableScenarios.isError && (
                  <p className="text-xs text-amber-300">
                    Scenario discovery unavailable.
                    You may still enter a saved scenario ID manually.
                  </p>
                )}

                {!availableScenarios.isFetching &&
                  !availableScenarios.isError &&
                  compatibleScenarios.length === 0 && (
                    <p className="text-xs text-slate-500">
                      No compatible scenarios found for this
                      forecast baseline and simulation method.
                    </p>
                  )}

                <label className="block space-y-2">
                  <span className="text-xs text-slate-400">
                    Saved scenario identifier
                  </span>

                  <input
                    value={scenarioId}
                    onChange={(event) =>
                      setScenarioId(
                        event.target.value,
                      )
                    }
                    placeholder="Enter scenario ID"
                    className="filter-input w-full"
                  />
                </label>

                <div className="flex flex-wrap gap-4 text-sm text-teal-400">
                  <Link to="/simulation">
                    Direct Scenario Lab
                  </Link>

                  <Link to="/simulation/macro">
                    Economic Scenario Lab
                  </Link>
                </div>

                {linkedScenarioStale && (
                  <p className="text-sm text-amber-300">
                    The linked scenario belongs to a
                    different baseline. Generate a
                    new scenario before planning.
                  </p>
                )}

                <label className="flex items-center gap-2 text-sm text-slate-400">
                  <input
                    type="checkbox"
                    checked={compareBaseline}
                    onChange={(event) =>
                      setCompareBaseline(
                        event.target.checked,
                      )
                    }
                    className="accent-teal-400"
                  />

                  Compare against original baseline
                </label>
              </div>
            )}

            <label className="block space-y-2">
              <span className="text-xs text-slate-400">
                Inventory source reference
              </span>

              <textarea
                value={inputReference}
                maxLength={1000}
                rows={2}
                placeholder="Specify inventory snapshot, warehouse report or planning assumptions."
                onChange={(event) =>
                  setInputReference(
                    event.target.value,
                  )
                }
                className="filter-input w-full"
              />
            </label>

            {dimensions.provisional && (
              <label className="flex items-center gap-2 text-sm text-amber-300">
                <input
                  type="checkbox"
                  checked={allowProvisional}
                  onChange={(event) =>
                    setAllowProvisional(
                      event.target.checked,
                    )
                  }
                  className="accent-teal-400"
                />

                Allow provisional forecast experiments
              </label>
            )}
          </section>

          <section className="panel space-y-5 p-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="font-semibold">
                  Operational inventory inputs
                </h2>

                <p className="mt-1 text-xs text-slate-400">
                  {records.length} inventory records
                </p>
              </div>

              <button
                type="button"
                disabled={
                  !planningDate ||
                  records.length >= 1000
                }
                onClick={addRecord}
                className="flex items-center gap-2 rounded-lg border border-teal-500/30 px-3 py-2 text-sm text-teal-400 disabled:opacity-40"
              >
                <Plus size={16} />

                Add inventory record
              </button>
            </div>

            {!records.length && (
              <p className="py-6 text-center text-sm text-slate-500">
                Select a planning date and add
                an inventory record to begin.
              </p>
            )}

            {records.map((record, index) => (
              <InventoryInputEditor
                key={record.id}
                index={index}
                record={record.value}
                series={dimensions.series}
                removable={true}
                onChange={(value) =>
                  setRecords((current) =>
                    current.map((item) =>
                      item.id === record.id
                        ? {
                            ...item,
                            value,
                          }
                        : item,
                    ),
                  )
                }
                onRemove={() =>
                  setRecords((current) =>
                    current.filter(
                      (item) =>
                        item.id !== record.id,
                    ),
                  )
                }
              />
            ))}

            {duplicateRecords && (
              <p className="text-sm text-amber-300">
                Duplicate SKU-region records
                must be removed.
              </p>
            )}

            {!canRun && !run.isPending && (
              <p className="text-xs text-slate-400">
                Complete all required inputs,
                resolve invalid values and authorize
                provisional forecasts if applicable.
              </p>
            )}

            <button
              type="button"
              disabled={!canRun}
              onClick={execute}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-teal-500 px-4 py-3 text-sm font-semibold text-slate-950 disabled:opacity-40"
            >
              <Play size={16} />

              {run.isPending
                ? "Calculating procurement plan…"
                : "Generate procurement plan"}
            </button>

            <p className="text-xs text-slate-500">
              Planner-supplied inventory inputs are
              not independently verified warehouse data.
              Generating a plan does not place an order.
            </p>
          </section>
        </>
      )}

      {tab === "recommendations" && result && (
        <>
          <section className="panel overflow-hidden">
            <div className="flex flex-wrap items-center justify-between gap-4 p-5">
              <h2 className="font-semibold">
                Replenishment action queue
              </h2>

              <select
                aria-label="Priority filter"
                value={priority}
                onChange={(event) => {
                  setPriority(
                    event.target.value as
                      ProcurementPriority | "all",
                  );

                  setOffset(0);
                  setSelectedKey("");
                }}
                className="filter-input"
              >
                {[
                  "all",
                  "high",
                  "medium",
                  "review",
                  "normal",
                  "unclassified",
                ].map((item) => (
                  <option
                    key={item}
                    value={item}
                  >
                    {titleCase(item)}
                  </option>
                ))}
              </select>
            </div>

            {recommendations.isFetching && (
              <p className="px-5 pb-4 text-xs text-slate-400">
                Loading recommendations…
              </p>
            )}

            <div className="overflow-x-auto">
              <table className="w-full whitespace-nowrap text-left text-sm">
                <thead className="bg-slate-900/60 text-xs text-slate-400">
                  <tr>
                    {[
                      "SKU / Region",
                      "Priority",
                      "Position",
                      "Lead-time demand",
                      "Reorder point",
                      "Target",
                      "Order",
                      "Unfulfilled",
                      "Cost",
                      "Risk",
                    ].map((label) => (
                      <th
                        key={label}
                        className="p-3 font-medium"
                      >
                        {label}
                      </th>
                    ))}
                  </tr>
                </thead>

                <tbody>
                  {recommendationRows.map(
                    (row) => {
                      const key =
                        JSON.stringify([
                          row.sku,
                          row.region,
                        ]);

                      return (
                        <tr
                          key={key}
                          className="border-t border-slate-800 hover:bg-slate-900/60"
                        >
                          <td className="p-3">
                            <button
                              type="button"
                              onClick={() =>
                                setSelectedKey(key)
                              }
                              className="text-left text-teal-400"
                            >
                              {row.sku}

                              <span className="block text-xs text-slate-400">
                                {row.region}
                              </span>
                            </button>
                          </td>

                          <td className="p-3">
                            <Priority
                              value={row.priority}
                            />
                          </td>

                          <td className="p-3">
                            {format(
                              row.inventory_position,
                            )}
                          </td>

                          <td className="p-3">
                            {format(
                              row.lead_time_demand,
                            )}
                          </td>

                          <td className="p-3">
                            {format(
                              row.reorder_point,
                            )}
                          </td>

                          <td className="p-3">
                            {format(
                              row.target_inventory,
                            )}
                          </td>

                          <td className="p-3 font-semibold text-teal-400">
                            {format(
                              row.recommended_units,
                            )}
                          </td>

                          <td className="p-3">
                            {format(
                              row.unfulfilled_units,
                            )}
                          </td>

                          <td className="p-3">
                            {row.estimated_cost === null
                              ? "—"
                              : `${row.currency} ${format(
                                  row.estimated_cost,
                                )}`}
                          </td>

                          <td className="p-3">
                            {titleCase(
                              row.risk_status,
                            )}
                          </td>
                        </tr>
                      );
                    },
                  )}
                </tbody>
              </table>
            </div>

            {!recommendationRows.length &&
              !recommendations.isFetching &&
              !recommendations.isError && (
                <p className="p-8 text-center text-sm text-slate-500">
                  No recommendations match this filter.
                </p>
              )}

            <Pagination
              offset={offset}
              total={
                recommendations.data?.total ??
                0
              }
              onChange={(value) => {
                setOffset(value);
                setSelectedKey("");
              }}
            />
          </section>

          <section className="panel p-5">
            <ProcurementPolicyChart
              record={selected}
            />
          </section>
        </>
      )}

      {tab === "comparison" &&
        result?.comparison_summary && (
          <>
            <section className="panel p-5">
              <h2 className="mb-5 font-semibold">
                Baseline versus scenario procurement
              </h2>

              <ProcurementComparisonChart
                data={
                  comparisons.data?.items ?? []
                }
              />
            </section>

            <section className="panel space-y-4 p-5">
              <h2 className="font-semibold">
                Portfolio comparison
              </h2>

              <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                {[
                  {
                    label: "Increased orders",
                    value:
                      result.comparison_summary
                        .increased_order_records,
                  },
                  {
                    label: "Decreased orders",
                    value:
                      result.comparison_summary
                        .decreased_order_records,
                  },
                  {
                    label: "Risk status changes",
                    value:
                      result.comparison_summary
                        .risk_changed_records,
                  },
                  {
                    label: "Unknown comparisons",
                    value:
                      result.comparison_summary
                        .unknown_comparisons,
                  },
                ].map((item) => (
                  <div
                    key={item.label}
                    className="rounded-lg bg-slate-900/60 p-3"
                  >
                    <p className="text-xs text-slate-400">
                      {item.label}
                    </p>

                    <p className="mt-2 text-xl font-semibold">
                      {format(item.value, 0)}
                    </p>
                  </div>
                ))}
              </div>

              {Object.entries(
                result.comparison_summary
                  .known_delta_cost_by_currency,
              ).map(([currency, value]) => (
                <div
                  key={currency}
                  className="flex justify-between rounded-lg border border-slate-800 p-3 text-sm"
                >
                  <span className="text-slate-400">
                    Known expenditure change ({currency})
                  </span>

                  <span>{signed(value)}</span>
                </div>
              ))}
            </section>

            <section className="panel overflow-hidden">
              <h2 className="border-b border-slate-800 p-5 font-semibold">
                SKU-region purchasing changes
              </h2>

              <div className="overflow-x-auto">
                <table className="w-full whitespace-nowrap text-left text-sm">
                  <thead className="text-xs text-slate-400">
                    <tr>
                      {[
                        "SKU",
                        "Region",
                        "Baseline order",
                        "Scenario order",
                        "Change",
                        "Change (%)",
                        "Risk status",
                      ].map((label) => (
                        <th
                          key={label}
                          className="p-3"
                        >
                          {label}
                        </th>
                      ))}
                    </tr>
                  </thead>

                  <tbody>
                    {comparisons.data?.items.map(
                      (row) => (
                        <tr
                          key={JSON.stringify([
                            row.sku,
                            row.region,
                          ])}
                          className="border-t border-slate-800"
                        >
                          <td className="p-3">
                            {row.sku}
                          </td>

                          <td className="p-3">
                            {row.region}
                          </td>

                          <td className="p-3">
                            {format(
                              row.baseline_order_units,
                            )}
                          </td>

                          <td className="p-3">
                            {format(
                              row.scenario_order_units,
                            )}
                          </td>

                          <td
                            className={`p-3 ${
                              (row.delta_order_units ?? 0) > 0
                                ? "text-amber-300"
                                : "text-slate-300"
                            }`}
                          >
                            {signed(
                              row.delta_order_units,
                            )}
                          </td>

                          <td className="p-3">
                            {row.delta_order_pct === null
                              ? "—"
                              : `${signed(
                                  row.delta_order_pct,
                                )}%`}
                          </td>

                          <td className="p-3">
                            {titleCase(
                              row.baseline_status,
                            )}
                            {" → "}
                            {titleCase(
                              row.scenario_status,
                            )}
                          </td>
                        </tr>
                      ),
                    )}
                  </tbody>
                </table>
              </div>

              <Pagination
                offset={comparisonOffset}
                total={
                  comparisons.data?.total ??
                  0
                }
                onChange={
                  setComparisonOffset
                }
              />
            </section>
          </>
        )}

      <footer className="rounded-xl border border-slate-800 p-4 text-xs leading-relaxed text-slate-500">
        Procurement intelligence is experimental.
        Actual stock movements, supplier schedules
        and achieved service levels require separate
        operational verification. No automatic
        purchase orders are enabled.
      </footer>
    </div>
  );
}
