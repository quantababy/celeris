
import type {
  DriverRelationship,
} from "../../types/features";

import EmptyState from "../ui/EmptyState";

interface Props {
  data: DriverRelationship[];

  onSelect: (
    row: DriverRelationship
  ) => void;
}

export default function MacroCorrelationHeatmap({
  data,
  onSelect,
}: Props) {

  if (!data.length) {

    return (
      <EmptyState
        title="Economic relationships unavailable"
        description="Verified economic indicator data is required before calculating lead-lag relationships."
      />
    );
  }

  const indicators = [
    ...new Set(
      data.map(row => row.Indicator)
    ),
  ].sort();

  const lags = [
    ...new Set(
      data.map(row => row.Lag)
    ),
  ].sort((a, b) => a - b);

  const lookup = new Map(
    data.map(row => [
      `${row.Indicator}:${row.Lag}`,
      row,
    ])
  );

  function color(
    value: number | null
  ) {

    if (value === null) {
      return "#1e293b";
    }

    const intensity =
      0.12 + Math.abs(value) * 0.65;

    return value >= 0
      ? `rgba(20,184,166,${intensity})`
      : `rgba(239,68,68,${intensity})`;
  }

  return (
    <div className="space-y-4">

      <div className="overflow-x-auto">

        <div
          className="grid min-w-max gap-1"
          style={{
            gridTemplateColumns:
              `140px repeat(${lags.length}, 58px)`,
          }}
        >

          <div className="p-2 text-xs text-slate-500">
            Indicator / lead
          </div>

          {lags.map(lag => (

            <div
              key={lag}
              className="p-2 text-center text-xs text-slate-500"
            >
              {lag}m
            </div>

          ))}

          {indicators.flatMap(indicator => [

            <div
              key={indicator}
              className="flex items-center truncate p-2 text-xs text-slate-300"
            >
              {indicator}
            </div>,

            ...lags.map(lag => {

              const row = lookup.get(
                `${indicator}:${lag}`
              );

              const value =
                row?.Correlation ?? null;

              return (

                <button
                  key={`${indicator}:${lag}`}

                  disabled={!row}

                  onClick={() => {
                    if (row) onSelect(row);
                  }}

                  title={
                    `${indicator} · ${lag} months`
                  }

                  className={`h-12 rounded-md text-xs font-medium tabular-nums hover:brightness-125 ${
                    row?.Selected
                      ? "ring-2 ring-teal-300"
                      : ""
                  }`}

                  style={{
                    background: color(value),
                  }}
                >

                  {value === null
                    ? "—"
                    : value.toFixed(2)}

                </button>

              );
            }),

          ])}

        </div>

      </div>

      <div className="flex flex-wrap gap-5 text-xs text-slate-400">

        <span className="flex items-center gap-2">
          <span className="h-3 w-3 rounded bg-red-500/70" />
          Negative correlation
        </span>

        <span className="flex items-center gap-2">
          <span className="h-3 w-3 rounded bg-teal-500/70" />
          Positive correlation
        </span>

        <span className="flex items-center gap-2">
          <span className="h-3 w-3 rounded bg-slate-700" />
          Unavailable
        </span>

        <span className="flex items-center gap-2">
          <span className="h-3 w-3 rounded border-2 border-teal-300" />
          Selected driver
        </span>

      </div>

      <p className="text-xs text-slate-500">
        Select a cell to inspect its statistical evidence.
        Correlation does not establish causality.
      </p>

    </div>
  );
}
