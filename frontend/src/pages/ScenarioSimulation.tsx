
import { useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Plus,
  Trash2,
  Play,
  RefreshCw,
  SlidersHorizontal,
  Activity,
  TrendingUp,
  Layers,
} from "lucide-react";

import ScenarioComparisonChart from "../components/charts/ScenarioComparisonChart";

import {
  useScenarioBaseline,
  useRunScenario,
  useScenarioReport,
} from "../hooks/useScenario";

import type {
  DemandShock,
  ScenarioScope,
  ScenarioManifest,
  ScenarioMonth,
  ScenarioFamily,
  ScenarioRegion,
  ScenarioSensitivity,
} from "../types/scenario";

function createShock(): DemandShock {
  return {
    shock_id: crypto.randomUUID(),
    name: "Demand adjustment",
    percentage: 0,
    scope: {},
    rationale: "",
  };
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

function signed(
  value: number | null | undefined,
  suffix = "",
) {
  if (value === null || value === undefined) {
    return "—";
  }

  return `${value > 0 ? "+" : ""}${format(
    value,
  )}${suffix}`;
}

export default function ScenarioSimulation() {
  const baseline = useScenarioBaseline();

  const run = useRunScenario();

  const [name, setName] =
    useState("Demand planning scenario");

  const [shocks, setShocks] = useState<
    DemandShock[]
  >(() => [createShock()]);

  const [allowProvisional, setAllowProvisional] =
    useState(false);

  const [result, setResult] =
    useState<ScenarioManifest | null>(null);

  const scenarioId =
    result?.scenario_id ?? "";

  const monthly =
    useScenarioReport<ScenarioMonth>(
      scenarioId,
      "monthly",
    );

  const families =
    useScenarioReport<ScenarioFamily>(
      scenarioId,
      "families",
      100,
    );

  const regions =
    useScenarioReport<ScenarioRegion>(
      scenarioId,
      "regions",
      100,
    );

  const sensitivity =
    useScenarioReport<ScenarioSensitivity>(
      scenarioId,
      "sensitivity",
    );

  const dimensions = baseline.data;

  const summary = result?.summary;

  const staleBaseline =
    Boolean(result) &&
    result?.baseline_run_id !==
      dimensions?.run_id;

  const invalidAssumption = shocks.some(
    (shock) =>
      !shock.name.trim() ||
      !shock.rationale.trim() ||
      !Number.isFinite(shock.percentage) ||
      shock.percentage < -100 ||
      shock.percentage > 200 ||
      Boolean(
        shock.scope.start &&
        shock.scope.end &&
        shock.scope.start > shock.scope.end,
      ),
  );

  const canRun =
    Boolean(dimensions) &&
    Boolean(name.trim()) &&
    !invalidAssumption &&
    !run.isPending &&
    (
      !dimensions?.provisional ||
      allowProvisional
    );

  function updateShock(
    id: string,
    changes: Partial<DemandShock>,
  ) {
    setShocks((current) =>
      current.map((shock) =>
        shock.shock_id === id
          ? { ...shock, ...changes }
          : shock,
      ),
    );
  }

  function updateScope(
    id: string,
    key: keyof ScenarioScope,
    value: string,
  ) {
    setShocks((current) =>
      current.map((shock) =>
        shock.shock_id === id
          ? {
              ...shock,
              scope: {
                ...shock.scope,
                [key]: value || undefined,
              },
            }
          : shock,
      ),
    );
  }

  function executeScenario() {
    if (!dimensions || !canRun) {
      return;
    }

    run.mutate(
      {
        name: name.trim(),

        baseline_run_id:
          dimensions.run_id,

        shocks,

        allow_overlap: false,

        allow_provisional:
          allowProvisional,
      },

      {
        onSuccess: (output) =>
          setResult(output),
      },
    );
  }

  const errors = [
    baseline.error,
    run.error,
    monthly.error,
    families.error,
    regions.error,
    sensitivity.error,
  ].filter(
    (error): error is Error =>
      error instanceof Error,
  );

  const cards = [
    {
      name: "Baseline demand",

      value: format(
        summary?.baseline_units,
      ),

      icon: Activity,
    },

    {
      name: "Scenario demand",

      value: format(
        summary?.scenario_units,
      ),

      icon: Layers,
    },

    {
      name: "Demand deviation",

      value: signed(
        summary?.delta_units,
      ),

      icon: TrendingUp,
    },

    {
      name: "Relative impact",

      value: signed(
        summary?.delta_pct,
        "%",
      ),

      icon: SlidersHorizontal,
    },
  ];

  const sensitivityRows =
    sensitivity.data?.items ?? [];

  const maxImpact = Math.max(
    1,
    ...sensitivityRows.map(
      (row) =>
        row.absolute_impact_units ?? 0,
    ),
  );

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-teal-400">
            Celeris / Decision Intelligence
          </p>

          <h1 className="mt-2 text-2xl font-semibold text-slate-100">
            Scenario Lab
          </h1>

          <p className="mt-1 text-sm text-slate-400">
            Demand stress testing and sensitivity analysis
          </p>
        </div>

        <button
          onClick={() => void baseline.refetch()}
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
      
      <nav className="flex flex-wrap gap-3">
        <span className="rounded-xl border border-teal-500/40 bg-teal-500/10 px-4 py-2 text-sm text-teal-400">
          Direct demand
        </span>

        <Link
          to="/simulation/macro"
          className="rounded-xl border border-slate-700 px-4 py-2 text-sm text-slate-400 hover:text-teal-400"
        >
          Economic simulation
        </Link>
      </nav>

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
              className="flex items-center gap-2 text-sm text-amber-300"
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

      {!dimensions ? (
        <div className="panel flex min-h-80 flex-col items-center justify-center gap-4 p-8 text-center">
          <SlidersHorizontal
            size={44}
            className="text-slate-600"
          />

          <h2 className="font-semibold">
            Baseline forecast unavailable
          </h2>

          <p className="max-w-md text-sm text-slate-400">
            Complete the upstream forecasting pipeline
            before running scenario experiments.
            No baseline demand will be fabricated.
          </p>

          {baseline.isLoading && (
            <p className="text-xs text-slate-500">
              Loading forecast baseline…
            </p>
          )}
        </div>
      ) : (
        <>
          <div className="panel p-5">
            <div className="flex flex-wrap justify-between gap-4">
              <div>
                <p className="text-xs text-slate-400">
                  Pinned baseline run
                </p>

                <p className="mt-2 font-mono text-sm">
                  {dimensions.run_id.slice(0, 16)}
                </p>

                <p className="mt-2 text-xs text-slate-500">
                  {dimensions.start} — {dimensions.end}
                </p>
              </div>

              <span
                className={`text-sm ${
                  dimensions.provisional
                    ? "text-amber-300"
                    : "text-teal-400"
                }`}
              >
                {dimensions.provisional
                  ? "Provisional baseline"
                  : "Production baseline"}
              </span>
            </div>

            {dimensions.provisional && (
              <label className="mt-4 flex items-center gap-2 text-sm text-slate-400">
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

                Allow experiments using provisional forecasts
              </label>
            )}
          </div>

          <div className="panel space-y-5 p-5">
            <div className="flex items-center justify-between">
              <h2 className="font-semibold">
                Scenario assumptions
              </h2>

              <button
                disabled={shocks.length >= 10}
                onClick={() =>
                  setShocks((current) => [
                    ...current,
                    createShock(),
                  ])
                }
                className="flex items-center gap-2 rounded-lg border border-teal-500/30 px-3 py-2 text-xs text-teal-400 disabled:opacity-40"
              >
                <Plus size={15} />
                Add assumption
              </button>
            </div>

            <label className="block space-y-2">
              <span className="text-xs text-slate-400">
                Scenario name
              </span>

              <input
                value={name}
                maxLength={120}
                onChange={(event) =>
                  setName(event.target.value)
                }
                className="filter-input w-full"
              />
            </label>

            {shocks.map((shock, index) => (
              <div
                key={shock.shock_id}
                className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/40 p-4"
              >
                <div className="flex items-center justify-between gap-3">
                  <span className="text-xs font-medium text-teal-400">
                    ASSUMPTION {index + 1}
                  </span>

                  <button
                    aria-label={`Remove assumption ${index + 1}`}
                    onClick={() =>
                      setShocks((current) =>
                        current.filter(
                          (item) =>
                            item.shock_id !==
                            shock.shock_id,
                        ),
                      )
                    }
                    className="rounded-lg p-2 text-slate-500 hover:bg-slate-800 hover:text-red-400"
                  >
                    <Trash2 size={16} />
                  </button>
                </div>

                <input
                  aria-label="Assumption name"
                  value={shock.name}
                  maxLength={120}
                  onChange={(event) =>
                    updateShock(
                      shock.shock_id,
                      { name: event.target.value },
                    )
                  }
                  className="filter-input w-full"
                />

                <div>
                  <div className="flex items-center justify-between gap-4">
                    <label className="text-sm text-slate-400">
                      Demand percentage change
                    </label>

                    <div className="flex items-center gap-2">
                      <input
                        aria-label="Demand percentage change"
                        type="number"
                        min={-100}
                        max={200}
                        step={1}
                        value={shock.percentage}
                        onChange={(event) =>
                          updateShock(
                            shock.shock_id,
                            {
                              percentage: Number(
                                event.target.value,
                              ),
                            },
                          )
                        }
                        className="filter-input w-24 text-right"
                      />

                      <span className="text-sm">%</span>
                    </div>
                  </div>

                  <input
                    aria-label="Demand shock slider"
                    type="range"
                    min={-100}
                    max={200}
                    step={1}
                    value={shock.percentage}
                    onChange={(event) =>
                      updateShock(
                        shock.shock_id,
                        {
                          percentage: Number(
                            event.target.value,
                          ),
                        },
                      )
                    }
                    className="mt-4 w-full accent-teal-400"
                  />

                  <div className="flex justify-between text-xs text-slate-500">
                    <span>−100%</span>
                    <span>+200%</span>
                  </div>
                </div>

                <div className="grid gap-3 md:grid-cols-3">
                  {[
                    {
                      key: "family" as const,
                      label: "Product family",
                      options:
                        dimensions.Product_Family,
                    },
                    {
                      key: "sku" as const,
                      label: "SKU",
                      options: dimensions.SKU_ID,
                    },
                    {
                      key: "region" as const,
                      label: "Region",
                      options: dimensions.Region,
                    },
                  ].map((field) => (
                    <label
                      key={field.key}
                      className="space-y-2"
                    >
                      <span className="text-xs text-slate-400">
                        {field.label}
                      </span>

                      <select
                        value={
                          shock.scope[field.key] ?? ""
                        }
                        onChange={(event) =>
                          updateScope(
                            shock.shock_id,
                            field.key,
                            event.target.value,
                          )
                        }
                        className="filter-input w-full"
                      >
                        <option value="">All</option>

                        {field.options.map(
                          (option) => (
                            <option
                              key={option}
                              value={option}
                            >
                              {option}
                            </option>
                          ),
                        )}
                      </select>
                    </label>
                  ))}
                </div>

                <div className="grid gap-3 md:grid-cols-2">
                  {(["start", "end"] as const).map(
                    (key) => (
                      <label
                        key={key}
                        className="space-y-2"
                      >
                        <span className="text-xs capitalize text-slate-400">
                          {key} month
                        </span>

                        <input
                          type="month"
                          min={
                            dimensions.start?.slice(0, 7)
                          }
                          max={
                            dimensions.end?.slice(0, 7)
                          }
                          value={
                            shock.scope[key]?.slice(0, 7)
                            ?? ""
                          }
                          onChange={(event) =>
                            updateScope(
                              shock.shock_id,
                              key,
                              event.target.value
                                ? `${event.target.value}-01`
                                : "",
                            )
                          }
                          className="filter-input w-full"
                        />
                      </label>
                    ),
                  )}
                </div>

                <label className="block space-y-2">
                  <span className="text-xs text-slate-400">
                    Business rationale
                  </span>

                  <textarea
                    rows={2}
                    maxLength={1000}
                    value={shock.rationale}
                    placeholder="Describe the assumption and why it is being tested."
                    onChange={(event) =>
                      updateShock(
                        shock.shock_id,
                        {
                          rationale:
                            event.target.value,
                        },
                      )
                    }
                    className="filter-input w-full resize-y"
                  />
                </label>
              </div>
            ))}

            {shocks.length === 0 && (
              <p className="text-sm text-slate-400">
                No assumptions. Running this scenario
                will reproduce the baseline forecast.
              </p>
            )}

            <p className="text-xs text-slate-500">
              Overlapping assumptions are rejected.
              Scenario calculations cannot overwrite
              the original baseline forecast.
            </p>

            <button
              disabled={!canRun}
              onClick={executeScenario}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-teal-500 px-4 py-3 text-sm font-semibold text-slate-950 hover:bg-teal-400 disabled:opacity-40"
            >
              <Play size={16} />

              {run.isPending
                ? "Running scenario…"
                : "Run scenario"}
            </button>
          </div>

          {result && (
            <>
              <div className="panel p-5">
                <h2 className="font-semibold">
                  {result.name}
                </h2>

                <p className="mt-1 text-xs text-slate-500">
                  Scenario {result.scenario_id.slice(0, 12)}
                  {" · "}
                  {result.duration_seconds.toFixed(3)} seconds
                </p>

                <p className="mt-3 text-xs text-slate-400">
                  Results below correspond to the saved
                  scenario, not unsaved assumption edits.
                </p>

                {staleBaseline && (
                  <p className="mt-3 text-sm text-amber-300">
                    The current baseline run differs from
                    this saved scenario's baseline.
                  </p>
                )}

                {result.warnings.map((warning) => (
                  <p
                    key={warning}
                    className="mt-2 text-xs text-amber-300"
                  >
                    {warning}
                  </p>
                ))}

                <Link
                  to={{
                    pathname: "/procurement",
                    search: new URLSearchParams({
                      kind: "direct_scenario",
                      scenario: result.scenario_id,
                      baseline: result.baseline_run_id,
                    }).toString(),
                  }}
                  className="mt-4 inline-flex items-center gap-2 rounded-lg border border-teal-500/30 bg-teal-500/10 px-4 py-2 text-sm text-teal-400 hover:bg-teal-500/20"
                >
                  Analyze procurement impact
                </Link>
                
              </div>

              <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
                {cards.map((card) => (
                  <div
                    key={card.name}
                    className="panel p-5"
                  >
                    <div className="flex items-center justify-between">
                      <p className="text-sm text-slate-400">
                        {card.name}
                      </p>

                      <card.icon
                        size={18}
                        className="text-teal-400"
                      />
                    </div>

                    <p className="mt-4 text-2xl font-semibold">
                      {card.value}
                    </p>
                  </div>
                ))}
              </div>

              <div className="panel p-5">
                <div className="mb-5">
                  <h2 className="font-semibold">
                    Baseline vs scenario
                  </h2>

                  <p className="mt-1 text-xs text-slate-400">
                    {format(
                      summary?.affected_rows,
                      0,
                    )} affected records
                    {" · "}
                    {format(
                      summary?.unknown_rows,
                      0,
                    )} unknown records
                  </p>
                </div>

                <ScenarioComparisonChart
                  data={monthly.data?.items ?? []}
                />
              </div>

              <div className="panel space-y-5 p-5">
                <h2 className="font-semibold">
                  Assumption sensitivity
                </h2>

                <p className="text-xs text-slate-400">
                  Marginal impact measured by removing
                  each assumption individually.
                </p>

                {sensitivityRows.map((row) => (
                  <div
                    key={row.shock_id}
                    className="space-y-2"
                  >
                    <div className="flex justify-between gap-4 text-sm">
                      <span>{row.name}</span>

                      <span>
                        {signed(
                          row.marginal_impact_units,
                          " units",
                        )}
                      </span>
                    </div>

                    <div className="relative flex h-4 overflow-hidden rounded-md bg-slate-800">
                      <div className="flex w-1/2 justify-end">
                        {(row.marginal_impact_units ?? 0) < 0 && (
                          <div
                            className="h-full bg-amber-400"
                            style={{
                              width: `${
                                100 *
                                (row.absolute_impact_units ?? 0) /
                                maxImpact
                              }%`,
                            }}
                          />
                        )}
                      </div>

                      <div className="w-1/2">
                        {(row.marginal_impact_units ?? 0) > 0 && (
                          <div
                            className="h-full bg-teal-400"
                            style={{
                              width: `${
                                100 *
                                (row.absolute_impact_units ?? 0) /
                                maxImpact
                              }%`,
                            }}
                          />
                        )}
                      </div>

                      <div className="absolute left-1/2 h-full w-px bg-slate-500" />
                    </div>
                  </div>
                ))}

                {!sensitivityRows.length && (
                  <p className="text-sm text-slate-500">
                    No assumption sensitivity available.
                  </p>
                )}
              </div>

              <div className="grid gap-4 xl:grid-cols-2">
                {[
                  {
                    title: "Product family impact",

                    rows:
                      families.data?.items.map(
                        (row) => ({
                          ...row,
                          label: row.Product_Family,
                        }),
                      ) ?? [],
                  },

                  {
                    title: "Regional impact",

                    rows:
                      regions.data?.items.map(
                        (row) => ({
                          ...row,
                          label: row.Region,
                        }),
                      ) ?? [],
                  },
                ].map((section) => (
                  <div
                    key={section.title}
                    className="panel overflow-hidden"
                  >
                    <h2 className="border-b border-slate-800 p-5 font-semibold">
                      {section.title}
                    </h2>

                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-sm">
                        <thead className="text-xs text-slate-400">
                          <tr>
                            {[
                              "Segment",
                              "Baseline",
                              "Scenario",
                              "Impact",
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
                          {section.rows.map(
                            (row) => (
                              <tr
                                key={row.label}
                                className="border-t border-slate-800"
                              >
                                <td className="p-3">
                                  {row.label}
                                </td>

                                <td className="p-3">
                                  {format(
                                    row.baseline_units,
                                  )}
                                </td>

                                <td className="p-3">
                                  {format(
                                    row.scenario_units,
                                  )}
                                </td>

                                <td
                                  className={`p-3 ${
                                    (row.delta_units ?? 0) < 0
                                      ? "text-amber-300"
                                      : "text-teal-400"
                                  }`}
                                >
                                  {signed(
                                    row.delta_units,
                                  )}
                                </td>
                              </tr>
                            ),
                          )}
                        </tbody>
                      </table>
                    </div>
                  </div>
                ))}
              </div>
            </>
          )}
        </>
      )}
    </div>
  );
}
