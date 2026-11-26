
import { useState } from "react";

import {
  Activity,
  Database,
  Layers,
  Network,
  Play,
  LoaderCircle,
  Clock,
} from "lucide-react";

import {
  useFeatureReport,
  useRunFeatures,
  useFeatureRegistry,
  useDriverOrigins,
  useMacroDrivers,
} from "../hooks/useFeatures";

import type {
  DriverRelationship,
} from "../types/features";

import MetricCard from
  "../components/ui/MetricCard";

import StatusBadge from
  "../components/ui/StatusBadge";

import EmptyState from
  "../components/ui/EmptyState";

import MacroCorrelationHeatmap from
  "../components/charts/MacroCorrelationHeatmap";

function format(
  value?: number | null,
  digits = 0
) {

  return value === null || value === undefined
    ? "—"
    : value.toLocaleString("en-US", {
        maximumFractionDigits: digits,
      });
}

export default function MacroDrivers() {

  const report = useFeatureReport();

  const run = useRunFeatures();

  const [origin, setOrigin] = useState("");

  const [selectedOnly, setSelectedOnly] =
    useState(false);

  const [search, setSearch] = useState("");

  const [evidenceKey, setEvidenceKey] =
    useState("");

  const [showRegistry, setShowRegistry] =
    useState(false);

  const manifest = report.data;

  const summary = manifest?.summary;

  const runId = manifest?.run_id ?? "";

  const ready = Boolean(
    manifest
    && (
      manifest.status === "completed"
      || manifest.status === "completed_provisional"
    )
  );

  const registry = useFeatureRegistry(
    runId,
    ready
  );

  const origins = useDriverOrigins(
    runId,
    ready
  );

  const activeOrigin =
    origin && origins.data?.includes(origin)
      ? origin
      : origins.data?.[0] ?? "";

  const drivers = useMacroDrivers(
    runId,
    activeOrigin,
    ready
  );

  const relationships = drivers.data ?? [];

  const selected = relationships.filter(
    row => row.Selected
  );

  const strongest = relationships.find(
    row => row.Correlation !== null
  );

  const evidence = relationships.find(
    row =>
      `${row.Indicator}:${row.Lag}` === evidenceKey
  );

  const filtered = relationships.filter(
    row => (
      (!selectedOnly || row.Selected)
      && row.Indicator.toLowerCase().includes(
        search.toLowerCase()
      )
    )
  );

  function selectEvidence(
    row: DriverRelationship
  ) {

    setEvidenceKey(
      `${row.Indicator}:${row.Lag}`
    );
  }

  const errors = [
    run.error,
    registry.error,
    origins.error,
    drivers.error,
  ].filter(Boolean);

  return (
    <div className="space-y-6">

      <section className="flex flex-wrap items-center justify-between gap-4">

        <div>

          <p className="text-xs font-semibold uppercase tracking-widest text-teal-400">
            Workstream 03
          </p>

          <h1 className="mt-2 text-3xl font-semibold text-white">
            Macroeconomic Intelligence
          </h1>

          <p className="mt-2 text-sm text-slate-400">
            Point-in-time economic drivers,
            feature diagnostics and forecast readiness.
          </p>

        </div>

        <button
          disabled={run.isPending}

          onClick={() => {
            setOrigin("");
            setEvidenceKey("");
            run.mutate();
          }}

          className="flex items-center gap-2 rounded-xl bg-teal-400 px-5 py-3 text-sm font-semibold text-slate-950 hover:bg-teal-300 disabled:opacity-50"
        >

          {run.isPending
            ? <LoaderCircle
                size={17}
                className="animate-spin"
              />
            : <Play size={17} />}

          {run.isPending
            ? "Building features..."
            : "Build features"}

        </button>

      </section>

      {manifest && (

        <section className="panel flex flex-wrap items-center justify-between gap-3 p-4">

          <StatusBadge
            status={
              manifest.status === "failed"
                ? "error"
                : manifest.ready_for_training
                  ? "success"
                  : "warning"
            }

            label={
              manifest.status.replaceAll("_", " ")
            }
          />

          <span className="text-xs text-slate-500">
            Run: {runId.slice(0, 12)}
            {" · "}
            {manifest.duration_seconds.toFixed(3)}s
          </span>

        </section>

      )}

      {report.isError && !manifest && (

        <p className="text-sm text-amber-400">
          No WS3 report loaded.
          Run the feature pipeline or check backend connectivity.
        </p>

      )}

      {errors.map((error, index) => (

        <p
          key={index}
          className="rounded-lg bg-red-500/10 p-3 text-sm text-red-400"
        >
          {error?.message}
        </p>

      ))}

      <div className="grid gap-4 sm:grid-cols-2 2xl:grid-cols-4">

        <MetricCard
          title="Training records"
          value={format(summary?.training_rows)}
          description="All persisted training partitions"
          icon={Database}
        />

        <MetricCard
          title="Model features"
          value={format(summary?.feature_count)}
          description="Registered model feature schema"
          icon={Layers}
        />

        <MetricCard
          title="Macro features"
          value={format(summary?.macro_feature_count)}
          description="Economic and availability features"
          icon={Activity}
        />

        <MetricCard
          title="Training partitions"
          value={format(summary?.training_partitions)}
          description="Memory-bounded feature batches"
          icon={Database}
        />

        <MetricCard
          title="Inference records"
          value={format(summary?.inference_rows)}
          description="Requested forecast combinations"
          icon={Network}
        />

        <MetricCard
          title="Selected drivers"
          value={
            drivers.data
              ? format(selected.length)
              : "—"
          }
          description="Passed screening at selected origin"
          icon={Activity}
        />

        <MetricCard
          title="Strongest observed lead"
          value={
            strongest
              ? `${strongest.Lag} months`
              : "—"
          }
          description={
            strongest?.Indicator
              ?? "No available correlation"
          }
          icon={Clock}
        />

        <MetricCard
          title="Backtest folds"
          value={format(summary?.backtest_folds?.length)}
          description="Prepared historical evaluation origins"
          icon={Layers}
        />

      </div>

      {!!manifest?.blockers.length && (

        <section className="panel space-y-3 p-5">

          <h2 className="font-semibold text-amber-400">
            Release blockers
          </h2>

          {manifest.blockers.map(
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

      <section className="panel space-y-5 p-5">

        <div className="flex flex-wrap items-center justify-between gap-4">

          <div>

            <h2 className="font-semibold">
              Economic Correlation Matrix
            </h2>

            <p className="mt-1 text-xs text-slate-500">
              Portfolio-level analysis.
              Independent of global SKU filters.
            </p>

          </div>

          <select
            className="filter-input max-w-52"

            value={activeOrigin}

            disabled={!origins.data?.length}

            onChange={event => {
              setOrigin(event.target.value);
              setEvidenceKey("");
            }}
          >

            {!origins.data?.length && (

              <option value="">
                No origins available
              </option>

            )}

            {origins.data?.map(value => (

              <option
                key={value}
                value={value}
              >
                {value.slice(0, 7)}
              </option>

            ))}

          </select>

        </div>

        <MacroCorrelationHeatmap
          data={relationships}
          onSelect={selectEvidence}
        />

      </section>

      {evidence && (

        <section className="panel space-y-4 p-5">

          <div className="flex items-center justify-between">

            <h2 className="font-semibold">
              {evidence.Indicator}
              {" · "}
              {evidence.Lag}-month lead
            </h2>

            <StatusBadge
              status={
                evidence.Selected
                  ? "success"
                  : "neutral"
              }

              label={
                evidence.Selected
                  ? "Selected"
                  : "Not selected"
              }
            />

          </div>

          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">

            {[
              ["Correlation", evidence.Correlation],
              ["Raw p-value", evidence.P_Value],
              ["Adjusted p-value", evidence.Adjusted_P_Value],
              ["Paired observations", evidence.Pairs],
            ].map(([label, value]) => (

              <div
                key={String(label)}
                className="rounded-xl border border-slate-800 p-4"
              >

                <p className="text-xs text-slate-500">
                  {label}
                </p>

                <p className="mt-2 text-xl font-semibold">
                  {format(value as number | null, 6)}
                </p>

              </div>

            ))}

          </div>

          <p className="text-xs text-slate-400">
            Demand transformation: {evidence.Demand_Transform}
            {" · "}
            Indicator transformation: {evidence.Indicator_Transform}
            {" · "}
            Valid shifts: {evidence.Valid_Shifts}
          </p>

        </section>

      )}

      <section className="panel space-y-4 p-5">

        <div className="flex flex-wrap items-center justify-between gap-4">

          <h2 className="font-semibold">
            Driver Screening Register
          </h2>

          <div className="flex flex-wrap items-center gap-4">

            <input
              className="filter-input max-w-52"
              placeholder="Search indicator"
              value={search}
              onChange={event =>
                setSearch(event.target.value)
              }
            />

            <label className="flex items-center gap-2 text-xs text-slate-400">

              <input
                type="checkbox"
                checked={selectedOnly}
                onChange={event =>
                  setSelectedOnly(event.target.checked)
                }
              />

              Selected only

            </label>

          </div>

        </div>

        {!filtered.length ? (

          <EmptyState
            title="No matching driver relationships"
            description="Build features or change the screening filters."
          />

        ) : (

          <div className="max-h-[460px] overflow-auto">

            <table className="w-full text-left text-xs">

              <thead className="sticky top-0 bg-slate-900 text-slate-500">

                <tr>
                  <th className="p-3">Indicator</th>
                  <th className="p-3">Lead</th>
                  <th className="p-3">Correlation</th>
                  <th className="p-3">Pairs</th>
                  <th className="p-3">p-value</th>
                  <th className="p-3">Adjusted p</th>
                  <th className="p-3">Screening</th>
                </tr>

              </thead>

              <tbody>

                {filtered.map(row => (

                  <tr
                    key={`${row.Indicator}:${row.Lag}`}

                    className="border-b border-slate-800/60"
                  >

                    <td className="p-3">

                      <button
                        className="text-left text-teal-300 hover:underline"

                        onClick={() =>
                          selectEvidence(row)
                        }
                      >
                        {row.Indicator}
                      </button>

                    </td>

                    <td className="p-3">
                      {row.Lag}m
                    </td>

                    <td className="p-3">
                      {format(row.Correlation, 4)}
                    </td>

                    <td className="p-3">
                      {row.Pairs}
                    </td>

                    <td className="p-3">
                      {format(row.P_Value, 6)}
                    </td>

                    <td className="p-3">
                      {format(row.Adjusted_P_Value, 6)}
                    </td>

                    <td className="p-3">

                      <StatusBadge
                        status={
                          row.Selected
                            ? "success"
                            : "neutral"
                        }

                        label={
                          row.Selected
                            ? "Selected"
                            : "Not selected"
                        }
                      />

                    </td>

                  </tr>

                ))}

              </tbody>

            </table>

          </div>

        )}

      </section>

      <section className="panel space-y-4 p-5">

        <h2 className="font-semibold">
          Rolling-Origin Evaluation Folds
        </h2>

        {!summary?.backtest_folds?.length ? (

          <EmptyState
            title="No backtest folds prepared"
            description="Historical evaluation artifacts become available after WS3 completes."
          />

        ) : (

          <div className="overflow-auto">

            <table className="w-full text-left text-xs">

              <thead className="text-slate-500">

                <tr>
                  <th className="p-3">Origin</th>
                  <th className="p-3">Evaluation records</th>
                  <th className="p-3">Label cutoff</th>
                  <th className="p-3">Maximum horizon</th>
                </tr>

              </thead>

              <tbody>

                {summary.backtest_folds.map(fold => (

                  <tr
                    key={fold.origin}
                    className="border-b border-slate-800"
                  >

                    <td className="p-3">
                      {fold.origin}
                    </td>

                    <td className="p-3">
                      {format(fold.evaluation_rows)}
                    </td>

                    <td className="p-3">
                      {fold.label_cutoff}
                    </td>

                    <td className="p-3">
                      {fold.maximum_horizon} months
                    </td>

                  </tr>

                ))}

              </tbody>

            </table>

          </div>

        )}

      </section>

      <section className="panel space-y-4 p-5">

        <div className="flex items-center justify-between">

          <h2 className="font-semibold">
            Model Feature Registry
          </h2>

          <button
            className="text-sm text-teal-400"

            onClick={() =>
              setShowRegistry(value => !value)
            }
          >
            {showRegistry ? "Hide" : "View features"}
          </button>

        </div>

        <p className="text-xs text-slate-400">
          {format(registry.data?.feature_count)}
          {" registered features"}
        </p>

        {showRegistry && (

          <div className="max-h-80 overflow-auto">

            {registry.data?.features.map(feature => (

              <div
                key={feature.name}

                className="flex justify-between gap-4 border-b border-slate-800 py-2 text-xs"
              >

                <span>{feature.name}</span>

                <span className="text-slate-500">
                  {feature.type}
                </span>

              </div>

            ))}

          </div>

        )}

      </section>

    </div>
  );
}
