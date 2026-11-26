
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
  ScenarioMonth,
} from "../../types/scenario";

interface Props {
  data: ScenarioMonth[];
}

export default function ScenarioComparisonChart({
  data,
}: Props) {
  if (!data.length) {
    return (
      <div className="flex h-72 items-center justify-center text-sm text-slate-500">
        No scenario observations available.
      </div>
    );
  }

  const rows = data.map((row) => ({
    ...row,

    month: row.Target_Date.slice(0, 7),
  }));

  const tooltipStyle = {
    background: "#101a2b",
    border: "1px solid #334155",
    borderRadius: 12,
    color: "#e2e8f0",
  };

  return (
    <div className="space-y-5">
      <div className="h-[340px]">
        <ResponsiveContainer
          width="100%"
          height="100%"
        >
          <ComposedChart data={rows}>
            <CartesianGrid
              vertical={false}
              stroke="#233147"
              strokeDasharray="3 4"
            />

            <XAxis
              dataKey="month"
              stroke="#94a3b8"
              tick={{ fontSize: 11 }}
              minTickGap={25}
            />

            <YAxis
              stroke="#94a3b8"
              tick={{ fontSize: 11 }}
              domain={[0, "auto"]}
              width={70}
            />

            <Tooltip
              contentStyle={tooltipStyle}
            />

            <Legend />

            <Line
              dataKey="baseline_units"
              name="Baseline demand"
              stroke="#94a3b8"
              strokeWidth={2}
              strokeDasharray="5 4"
              dot={false}
              connectNulls={false}
            />

            <Line
              dataKey="scenario_units"
              name="Scenario demand"
              stroke="#2dd4bf"
              strokeWidth={2.5}
              dot={false}
              connectNulls={false}
            />
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      <div className="border-t border-slate-800 pt-5">
        <h3 className="text-sm font-medium">
          Monthly demand deviation
        </h3>

        <div className="mt-4 h-48">
          <ResponsiveContainer
            width="100%"
            height="100%"
          >
            <ComposedChart data={rows}>
              <CartesianGrid
                vertical={false}
                stroke="#233147"
                strokeDasharray="3 4"
              />

              <XAxis
                dataKey="month"
                stroke="#94a3b8"
                tick={{ fontSize: 10 }}
                minTickGap={30}
              />

              <YAxis
                stroke="#94a3b8"
                tick={{ fontSize: 10 }}
              />

              <Tooltip
                contentStyle={tooltipStyle}
              />

              <ReferenceLine
                y={0}
                stroke="#64748b"
              />

              <Bar
                dataKey="delta_units"
                name="Demand deviation"
                fill="#a78bfa"
                maxBarSize={25}
              />
            </ComposedChart>
          </ResponsiveContainer>
        </div>
      </div>

      <p className="text-xs text-slate-400">
        Scenario estimates are conditional on the submitted
        assumptions and the selected simulation method.
        Missing totals remain unavailable.
        These results do not replace the official forecast.
      </p>
    </div>
  );
}
