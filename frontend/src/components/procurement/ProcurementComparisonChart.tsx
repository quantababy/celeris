
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";

import type {
  ProcurementComparison,
} from "../../types/procurement";

interface Props {
  data: ProcurementComparison[];
}

export default function ProcurementComparisonChart({
  data,
}: Props) {
  const comparable = data.filter(
    (row) =>
      row.baseline_order_units !== null &&
      row.scenario_order_units !== null,
  );

  const rows = [...comparable]
    .sort(
      (a, b) =>
        Math.abs(b.delta_order_units ?? 0) -
        Math.abs(a.delta_order_units ?? 0),
    )
    .slice(0, 15)
    .map((row) => ({
      ...row,
      label: `${row.sku} / ${row.region}`,
    }));

  if (!rows.length) {
    return (
      <div className="flex h-64 items-center justify-center text-sm text-slate-500">
        No comparable procurement quantities available.
      </div>
    );
  }

  return (
    <div className="space-y-3">
      <div
        style={{
          height: Math.max(
            260,
            rows.length * 55,
          ),
        }}
      >
        <ResponsiveContainer
          width="100%"
          height="100%"
        >
          <BarChart
            layout="vertical"
            data={rows}
          >
            <CartesianGrid
              horizontal={false}
              stroke="#233147"
              strokeDasharray="3 4"
            />

            <XAxis
              type="number"
              stroke="#94a3b8"
              tick={{ fontSize: 11 }}
              domain={[0, "auto"]}
            />

            <YAxis
              type="category"
              dataKey="label"
              width={140}
              stroke="#94a3b8"
              tick={{ fontSize: 10 }}
            />

            <Tooltip
              contentStyle={{
                background: "#101a2b",
                border: "1px solid #334155",
                borderRadius: 12,
              }}
            />

            <Legend />

            <Bar
              dataKey="baseline_order_units"
              name="Baseline purchase"
              fill="#94a3b8"
              radius={[0, 4, 4, 0]}
              maxBarSize={18}
            />

            <Bar
              dataKey="scenario_order_units"
              name="Scenario purchase"
              fill="#2dd4bf"
              radius={[0, 4, 4, 0]}
              maxBarSize={18}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>

      <p className="text-xs text-slate-500">
        Showing up to 15 comparable records with the
        largest absolute purchasing changes on the
        current report page. Unavailable comparisons
        are excluded from this chart, not replaced
        with zero.
      </p>
    </div>
  );
}
