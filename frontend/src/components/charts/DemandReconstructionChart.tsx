import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
} from "recharts";

import type { DemandPoint } from
  "../../types/anomalies";

import EmptyState from "../ui/EmptyState";

interface Props {
  data: DemandPoint[];
}

export default function DemandReconstructionChart({
  data,
}: Props) {

  if (!data.length) {

    return (
      <EmptyState
        title="Demand series unavailable"
        description="Run the upstream cleaning and anomaly pipelines to generate demand observations."
      />
    );
  }

  const points = data.map((row) => ({
    ...row,
    month: row.Date.slice(0, 7),
  }));

  const incomplete = data.filter(
    (row) => row.unknown_rows > 0
  ).length;

  return (
    <div className="space-y-4">

      <div className="h-[350px] w-full">

        <ResponsiveContainer
          width="100%"
          height="100%"
        >

          <LineChart
            data={points}
            margin={{
              top: 10,
              right: 15,
              bottom: 10,
              left: 5,
            }}
          >

            <CartesianGrid
              stroke="#263244"
              strokeDasharray="4 4"
              vertical={false}
            />

            <XAxis
              dataKey="month"
              tick={{ fontSize: 11 }}
              stroke="#64748b"
              minTickGap={30}
            />

            <YAxis
              tick={{ fontSize: 11 }}
              stroke="#64748b"
              tickFormatter={(v) =>
                Number(v).toLocaleString()
              }
            />

            <Tooltip
              contentStyle={{
                background: "#0e1625",
                border: "1px solid #263244",
                borderRadius: "10px",
              }}
              labelStyle={{
                color: "#e2e8f0",
              }}
            />

            <Legend />

            <Line
              type="linear"
              dataKey="observed"
              name="Observed shipments"
              stroke="#60a5fa"
              strokeWidth={2}
              dot={false}
              connectNulls={false}
            />

            <Line
              type="linear"
              dataKey="unconstrained"
              name="Unconstrained demand"
              stroke="#2dd4bf"
              strokeWidth={2.5}
              dot={false}
              connectNulls={false}
            />

          </LineChart>

        </ResponsiveContainer>

      </div>

      <p className="text-xs text-slate-500">
        Both series use comparable observations only.
        Unknown demand is excluded, not replaced with zero.
      </p>

      {incomplete > 0 && (

        <p className="rounded-lg bg-amber-500/5 p-3 text-xs text-amber-400">
          {incomplete} monthly periods contain unresolved
          demand. Portfolio totals may be incomplete.
        </p>

      )}

    </div>
  );
}