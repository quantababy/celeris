
import {
  ResponsiveContainer,
  ComposedChart,
  Line,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  ReferenceLine,
} from "recharts";

import type {
  ReportRow,
  ReportValue,
} from "../../types/productIntelligence";

interface Props {
  rows: ReportRow[];
  loading?: boolean;
  error?: string;
}

function numeric(
  value: ReportValue | undefined,
): number | null {
  if (
    value === null ||
    value === undefined ||
    typeof value === "boolean" ||
    value === ""
  ) {
    return null;
  }

  const result = Number(value);

  return Number.isFinite(result)
    ? result
    : null;
}

export default function StockoutRecoveryChart({
  rows,
  loading,
  error,
}: Props) {
  const data = rows.map((row) => ({
    month: String(row.Date).slice(0, 7),

    observed: numeric(
      row.observed_comparable_units,
    ),

    unconstrained: numeric(
      row.unconstrained_comparable_units,
    ),

    adjustment: numeric(
      row.net_demand_adjustment,
    ),
  }));

  return (
    <section className="panel space-y-4 p-5">
      <div>
        <h2 className="font-semibold">
          Historical demand recovery
        </h2>

        <p className="mt-1 text-xs text-slate-400">
          Comparable portfolio demand and signed
          reconstruction adjustments.
        </p>
      </div>

      {error ? (
        <p className="py-8 text-center text-sm text-amber-300">
          {error}
        </p>
      ) : loading ? (
        <p className="py-8 text-center text-sm text-slate-400">
          Loading monthly observations…
        </p>
      ) : !data.length ? (
        <p className="py-8 text-center text-sm text-slate-500">
          Historical demand evidence unavailable.
        </p>
      ) : (
        <div className="h-[340px]">
          <ResponsiveContainer
            width="100%"
            height="100%"
          >
            <ComposedChart data={data}>
              <CartesianGrid
                stroke="#233147"
                strokeDasharray="3 4"
              />

              <XAxis
                dataKey="month"
                stroke="#94a3b8"
                tick={{ fontSize: 10 }}
                minTickGap={28}
              />

              <YAxis
                yAxisId="demand"
                stroke="#94a3b8"
                tick={{ fontSize: 11 }}
              />

              <YAxis
                yAxisId="adjustment"
                orientation="right"
                stroke="#f59e0b"
                tick={{ fontSize: 11 }}
              />

              <Tooltip
                contentStyle={{
                  background: "#101a2b",
                  border: "1px solid #334155",
                  borderRadius: 12,
                }}
              />

              <Legend />

              <ReferenceLine
                yAxisId="adjustment"
                y={0}
                stroke="#64748b"
              />

              <Bar
                yAxisId="adjustment"
                dataKey="adjustment"
                name="Net adjustment"
                fill="#f59e0b"
                opacity={0.45}
                radius={[3, 3, 0, 0]}
                maxBarSize={24}
              />

              <Line
                yAxisId="demand"
                type="linear"
                dataKey="observed"
                name="Observed demand"
                stroke="#94a3b8"
                strokeWidth={2}
                dot={false}
                connectNulls={false}
              />

              <Line
                yAxisId="demand"
                type="linear"
                dataKey="unconstrained"
                name="Unconstrained demand"
                stroke="#2dd4bf"
                strokeWidth={2.5}
                dot={false}
                connectNulls={false}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      )}

      <p className="text-xs leading-relaxed text-slate-500">
        The monthly chart uses portfolio-level
        aggregates. Missing observations are not
        interpolated. Demand adjustments may be
        negative when earlier backorders are fulfilled.
        Net adjustment is not equivalent to lost sales.
      </p>
    </section>
  );
}
