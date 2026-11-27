
import { useState } from "react";

import { Link } from "react-router-dom";

import {
  Plus,
  Trash2,
  Play,
  RefreshCw,
  AlertTriangle,
  CheckCircle2,
  ChartNoAxesCombined,
} from "lucide-react";

import ScenarioComparisonChart from
  "../components/charts/ScenarioComparisonChart";

import {
  useMacroBaseline,
  useRunMacroScenario,
  useMacroScenarioReport,
} from "../hooks/useMacroScenario";

import type {
  MacroShock,
  MacroScenarioManifest,
  MacroSensitivity,
} from "../types/macroScenario";

import type {
  ScenarioMonth,
} from "../types/scenario";


function format(
  value: number | null | undefined,
) {
  return value == null
    ? "—"
    : value.toLocaleString(undefined, {
        maximumFractionDigits: 2,
      });
}


function newShock(): MacroShock {

  return {
    shock_id: crypto.randomUUID(),
    indicator: "",
    operation: "percentage",
    magnitude: 0,
    start: "",
    end: "",
    rationale: "",
  };
}


export default function MacroScenarioLab() {

  const baseline = useMacroBaseline();

  const mutation = useRunMacroScenario();

  const [name, setName] = useState(
    "Economic stress test",
  );

  const [shocks, setShocks] =
    useState<MacroShock[]>(
      () => [newShock()],
    );

  const [provisional, setProvisional] =
    useState(false);

  const [result, setResult] =
    useState<MacroScenarioManifest | null>(
      null,
    );

  const data = baseline.data;

  const monthly =
    useMacroScenarioReport<ScenarioMonth>(
      result?.scenario_id ?? "",
      "monthly",
    );

  const sensitivity =
    useMacroScenarioReport<MacroSensitivity>(
      result?.scenario_id ?? "",
      "sensitivity",
    );

  function update(
    id: string,
    patch: Partial<MacroShock>,
  ) {

    setShocks((items) =>

      items.map((item) =>

        item.shock_id === id

          ? { ...item, ...patch }

          : item,
      ),
    );
  }

  const invalid = shocks.some((shock) => {

    const indicator = data?.indicators.find(
      (item) =>
        item.indicator === shock.indicator,
    );

    return (

      !indicator ||

      !shock.rationale.trim() ||

      !shock.start ||

      !shock.end ||

      shock.start > shock.end ||

      !indicator.available_months.includes(
        shock.start,
      ) ||

      !indicator.available_months.includes(
        shock.end,
      ) ||

      !Number.isFinite(shock.magnitude) ||

      (
        shock.operation === "percentage" &&

        (
          shock.magnitude < -50 ||

          shock.magnitude > 100
        )
      ) ||

      Math.abs(shock.magnitude) > 1000000
    );
  });

  const canRun = Boolean(

    data &&

    name.trim() &&

    !invalid &&

    !mutation.isPending &&

    (
      !data.provisional ||
      provisional
    ),
  );

  function execute() {

    if (!data || !canRun) {
      return;
    }

    mutation.mutate(

      {
        name: name.trim(),

        baseline_run_id:
          data.run_id,

        origin:
          data.origin,

        shocks,

        allow_provisional:
          provisional,
      },

      {
        onSuccess: setResult,
      },
    );
  }

  const errors = [

    baseline.error,

    mutation.error,

    monthly.error,

    sensitivity.error,

  ].filter(
    (error): error is Error =>
      error instanceof Error,
  );

  return (

    <div className="space-y-6">

      <header className="flex flex-wrap justify-between gap-4">

        <div>

          <p className="text-xs font-semibold uppercase tracking-widest text-teal-400">
            Celeris / Economic Intelligence
          </p>

          <h1 className="mt-2 text-2xl font-semibold">
            Macroeconomic Scenario Lab
          </h1>

          <p className="mt-2 text-sm text-slate-400">
            Economic projections and frozen-model sensitivity.
          </p>

        </div>

        <button

          onClick={() => void baseline.refetch()}

          className="flex items-center gap-2 rounded-xl border border-slate-700 px-4 py-2 text-sm"
        >

          <RefreshCw size={15} />

          Refresh

        </button>

      </header>

      <nav className="flex flex-wrap gap-3">

        <Link

          to="/simulation"

          className="rounded-xl border border-slate-700 px-4 py-2 text-sm text-slate-400"
        >

          Direct demand

        </Link>

        <span className="rounded-xl border border-teal-500/40 bg-teal-500/10 px-4 py-2 text-sm text-teal-400">

          Economic simulation

        </span>

      </nav>

      {errors.map((error, index) => (

        <div

          key={`${index}-${error.message}`}

          className="panel flex gap-3 p-4 text-sm text-amber-300"
        >

          <AlertTriangle
            size={18}
            className="shrink-0"
          />

          {error.message}

        </div>

      ))}

      {!data ? (

        <div className="panel flex min-h-80 flex-col items-center justify-center gap-4 p-8 text-center">

          <ChartNoAxesCombined

            size={44}

            className="text-slate-600"
          />

          <h2 className="font-semibold">

            Economic simulation unavailable

          </h2>

          <p className="max-w-md text-sm text-slate-400">

            Verified economic projections, frozen models
            and authorized source contracts are required.

          </p>

        </div>

      ) : (

        <>

          <div className="panel p-5">

            <p className="text-xs text-slate-400">
              Baseline forecast run
            </p>

            <p className="mt-2 font-mono text-sm">
              {data.run_id}
            </p>

            <p className="mt-2 text-xs text-slate-400">
              Forecast origin: {data.origin}
            </p>

            {data.provisional && (

              <label className="mt-4 flex items-center gap-2 text-sm text-amber-300">

                <input

                  type="checkbox"

                  checked={provisional}

                  onChange={(event) =>

                    setProvisional(
                      event.target.checked,
                    )
                  }
                />

                Allow provisional model experiments

              </label>

            )}

          </div>

          <div className="panel space-y-5 p-5">

            <div className="flex justify-between">

              <h2 className="font-semibold">

                Economic assumptions

              </h2>

              <button

                disabled={shocks.length >= 10}

                onClick={() =>

                  setShocks((items) => [

                    ...items,

                    newShock(),
                  ])
                }

                className="flex items-center gap-2 text-sm text-teal-400 disabled:opacity-40"
              >

                <Plus size={16} />

                Add assumption

              </button>

            </div>

            <input

              aria-label="Scenario name"

              value={name}

              maxLength={120}

              onChange={(event) =>
                setName(event.target.value)
              }

              className="filter-input w-full"
            />

            {shocks.map((shock, index) => {

              const indicator =
                data.indicators.find(

                  (item) =>
                    item.indicator ===
                    shock.indicator,
                );

              const months =
                indicator?.available_months ?? [];

              return (

                <section

                  key={shock.shock_id}

                  className="space-y-4 rounded-xl border border-slate-800 p-4"
                >

                  <div className="flex justify-between">

                    <p className="text-xs font-medium text-teal-400">

                      ASSUMPTION {index + 1}

                    </p>

                    <button

                      aria-label="Remove assumption"

                      onClick={() =>

                        setShocks((items) =>

                          items.filter(

                            (item) =>
                              item.shock_id !==
                              shock.shock_id,
                          ),
                        )
                      }

                      className="text-slate-500 hover:text-red-400"
                    >

                      <Trash2 size={17} />

                    </button>

                  </div>

                  <label className="block space-y-2">

                    <span className="text-xs text-slate-400">
                      Economic indicator
                    </span>

                    <select

                      value={shock.indicator}

                      className="filter-input w-full"

                      onChange={(event) =>

                        update(
                          shock.shock_id,

                          {
                            indicator:
                              event.target.value,

                            start: "",

                            end: "",
                          },
                        )
                      }
                    >

                      <option value="">
                        Select verified indicator
                      </option>

                      {data.indicators.map(
                        (item) => (

                          <option

                            key={item.indicator}

                            value={item.indicator}
                          >

                            {item.indicator}
                            {" — "}
                            {item.lead_months} month lead

                          </option>

                        ),
                      )}

                    </select>

                  </label>

                  <div className="grid gap-3 md:grid-cols-2">

                    <label className="space-y-2">

                      <span className="text-xs text-slate-400">
                        Adjustment type
                      </span>

                      <select

                        value={shock.operation}

                        onChange={(event) =>

                          update(

                            shock.shock_id,

                            {
                              operation:
                                event.target.value as
                                  MacroShock["operation"],

                              magnitude: 0,
                            },
                          )
                        }

                        className="filter-input w-full"
                      >

                        <option value="percentage">
                          Percentage
                        </option>

                        <option value="absolute">
                          Absolute indicator units
                        </option>

                      </select>

                    </label>

                    <label className="space-y-2">

                      <span className="text-xs text-slate-400">

                        Adjustment magnitude

                      </span>

                      <input

                        type="number"

                        value={shock.magnitude}

                        min={
                          shock.operation === "percentage"
                            ? -50
                            : -1000000
                        }

                        max={
                          shock.operation === "percentage"
                            ? 100
                            : 1000000
                        }

                        onChange={(event) =>

                          update(

                            shock.shock_id,

                            {
                              magnitude: Number(
                                event.target.value,
                              ),
                            },
                          )
                        }

                        className="filter-input w-full"
                      />

                    </label>

                  </div>

                  {shock.operation === "percentage" && (

                    <input

                      aria-label="Projection shock"

                      type="range"

                      min={-50}

                      max={100}

                      step={1}

                      value={shock.magnitude}

                      onChange={(event) =>

                        update(

                          shock.shock_id,

                          {
                            magnitude: Number(
                              event.target.value,
                            ),
                          },
                        )
                      }

                      className="w-full accent-teal-400"
                    />

                  )}

                  <div className="grid gap-3 md:grid-cols-2">

                    {(["start", "end"] as const).map(
                      (field) => (

                        <label

                          key={field}

                          className="space-y-2"
                        >

                          <span className="text-xs capitalize text-slate-400">

                            {field} month

                          </span>

                          <select

                            value={shock[field]}

                            onChange={(event) =>

                              update(

                                shock.shock_id,

                                {
                                  [field]:
                                    event.target.value,
                                },
                              )
                            }

                            className="filter-input w-full"
                          >

                            <option value="">
                              Select month
                            </option>

                            {months.map((month) => (

                              <option
                                key={month}
                                value={month}
                              >

                                {month.slice(0, 7)}

                              </option>

                            ))}

                          </select>

                        </label>

                      ),
                    )}

                  </div>

                  <textarea

                    aria-label="Economic scenario rationale"

                    placeholder="Explain the economic assumption."

                    rows={2}

                    maxLength={1000}

                    value={shock.rationale}

                    onChange={(event) =>

                      update(

                        shock.shock_id,

                        {
                          rationale:
                            event.target.value,
                        },
                      )
                    }

                    className="filter-input w-full"
                  />

                </section>

              );
            })}

            <p className="text-xs text-slate-500">

              Economic inputs are modified, not demand itself.
              Models, driver lags and selection remain frozen.

            </p>

            <button

              disabled={!canRun}

              onClick={execute}

              className="flex w-full items-center justify-center gap-2 rounded-xl bg-teal-500 px-4 py-3 font-semibold text-slate-950 disabled:opacity-40"
            >

              <Play size={16} />

              {mutation.isPending

                ? "Rescoring frozen models…"

                : "Run economic scenario"}

            </button>

          </div>

        </>

      )}

      {result && (

        <>

          <div className="panel space-y-3 p-5">

            <h2 className="font-semibold">

              {result.name}

            </h2>

            <p className="text-xs text-slate-400">

              Saved experiment · {result.scenario_id}

            </p>

            {data?.run_id !== result.baseline_run_id && (

              <p className="text-sm text-amber-300">

                This result uses an earlier baseline run.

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

            <Link
              to={{
                pathname: "/procurement",
                search: new URLSearchParams({
                  kind: "macro_scenario",
                  scenario: result.scenario_id,
                  baseline: result.baseline_run_id,
                }).toString(),
              }}
              className="mt-4 inline-flex items-center gap-2 rounded-lg border border-teal-500/30 bg-teal-500/10 px-4 py-2 text-sm text-teal-400 hover:bg-teal-500/20"
            >
              Analyze procurement impact
            </Link>

          </div>

          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">

            {[

              {
                name: "Baseline units",

                value:
                  result.summary.baseline_units,
              },

              {
                name: "Scenario units",

                value:
                  result.summary.scenario_units,
              },

              {
                name: "Demand deviation",

                value:
                  result.summary.delta_units,
              },

              {
                name: "Demand impact (%)",

                value:
                  result.summary.delta_pct,
              },

            ].map((item) => (

              <div key={item.name} className="panel p-5">

                <p className="text-sm text-slate-400">
                  {item.name}
                </p>

                <p className="mt-3 text-2xl font-semibold">
                  {format(item.value)}
                </p>

              </div>

            ))}

          </div>

          <div className="panel space-y-4 p-5">

            <h2 className="font-semibold">
              Model parity
            </h2>

            {[

              {
                name: "Restored ML models",

                report: result.ml_parity,
              },

              {
                name: "Frozen ensemble",

                report: result.ensemble_parity,
              },

            ].map((item) => (

              <div

                key={item.name}

                className="flex justify-between text-sm"
              >

                {item.name}

                <span className="flex items-center gap-2 text-teal-400">

                  {item.report.passed && (
                    <CheckCircle2 size={16} />
                  )}

                  {item.report.passed

                    ? "Passed"

                    : "Failed"}

                </span>

              </div>

            ))}

          </div>

          <div className="panel p-5">

            <h2 className="mb-5 font-semibold">
              Economic scenario comparison
            </h2>

            <ScenarioComparisonChart

              data={monthly.data?.items ?? []}
            />

          </div>

          <div className="grid gap-4 xl:grid-cols-2">

            <div className="panel space-y-4 p-5">

              <h2 className="font-semibold">

                Assumption sensitivity

              </h2>

              {sensitivity.data?.items.map((row) => (

                <div

                  key={row.shock_id}

                  className="flex justify-between gap-4 border-b border-slate-800 pb-3 text-sm"
                >

                  <span>{row.name}</span>

                  <span>

                    {format(
                      row.marginal_impact_units,
                    )} units

                  </span>

                </div>

              ))}

            </div>

            <div className="panel space-y-4 p-5">

              <h2 className="font-semibold">
                Model response breakdown
              </h2>

              {Object.entries(

                result.model_response_counts,

              ).map(([key, value]) => (

                <div

                  key={key}

                  className="flex justify-between gap-3 text-sm"
                >

                  <span className="text-slate-400">

                    {key.replaceAll("_", " ")}

                  </span>

                  <span>{format(value)}</span>

                </div>

              ))}

            </div>

          </div>

          <div className="panel space-y-3 p-5">

            <h2 className="font-semibold">

              Changed economic features

            </h2>

            {result.changed_features.map(
              (feature) => (

                <p

                  key={feature}

                  className="break-all font-mono text-xs text-teal-400"
                >

                  {feature}

                </p>

              ),
            )}

            {!result.changed_features.length && (

              <p className="text-sm text-slate-400">

                No economic feature values changed.

              </p>

            )}

          </div>

        </>

      )}

    </div>
  );
}
