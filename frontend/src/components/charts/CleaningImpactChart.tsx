
import {
  BarChart,
  Bar,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import EmptyState from "../ui/EmptyState";

interface Props {
  values: Record<string, number>;
}

export default function CleaningImpactChart({
  values,
}: Props) {

  const data = Object.entries(values)
    .sort(([left], [right]) =>
      left.localeCompare(right)
    )
    .map(([rule, count]) => ({
      rule,
      count,
    }));

  if (!data.length) {

    return (
      <EmptyState
        title="No audit entries"
        description="Cleaning-rule impacts will appear after processing source records."
      />
    );
  }

  return (
    <div className="h-[300px] w-full">

      <ResponsiveContainer
        width="100%"
        height="100%"
      >

        <BarChart
          data={data}
          margin={{
            top: 15,
            right: 10,
            bottom: 5,
            left: 0,
          }}
        >

          <CartesianGrid
            stroke="#1f2a3a"
            strokeDasharray="3 3"
            vertical={false}
          />

          <XAxis
            dataKey="rule"
            stroke="#64748b"
            tick={{ fontSize: 12 }}
            axisLine={false}
            tickLine={false}
          />

          <YAxis
            stroke="#64748b"
            allowDecimals={false}
            axisLine={false}
            tickLine={false}
            tick={{ fontSize: 12 }}
          />

          <Tooltip
            cursor={{
              fill: "rgba(255,255,255,0.03)",
            }}
            contentStyle={{
              background: "#0e1625",
              border: "1px solid #263244",
              borderRadius: "10px",
              color: "#e2e8f0",
            }}
            labelStyle={{
              color: "#94a3b8",
            }}
            itemStyle={{
              color: "#2dd4bf",
            }}
          />

          <Bar
            dataKey="count"
            name="Audit entries"
            fill="#2dd4bf"
            radius={[5, 5, 0, 0]}
            maxBarSize={42}
            animationDuration={500}
          />

        </BarChart>

      </ResponsiveContainer>

    </div>
  );
}
