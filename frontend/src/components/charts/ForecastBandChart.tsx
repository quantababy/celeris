
import {
  ComposedChart,
  Area,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";

import type {
  ForecastSeries,
} from "../../types/forecast";

interface Props {
  data: ForecastSeries[];
}

function formatMonth(value: string) {
  const [year, month] = value
    .slice(0, 10)
    .split("-");

  return `${month}/${year.slice(2)}`;
}

export default function ForecastBandChart({
  data,
}: Props) {
  if (!data.length) {
    return (
      <div className="flex h-80 items-center justify-center text-sm text-slate-500">
        No forecast observations available.
      </div>
    );
  }

  const hasIntervals = data.some(
    (row) =>
      row.P10 !== null &&
      row.P90 !== null,
  );

  const chartData = data.map((row) => ({
    ...row,

    Month: formatMonth(row.Date),

    Interval:
      row.P10 !== null &&
      row.P90 !== null
        ? [row.P10, row.P90]
        : null,
  }));

  return (
    <div>
      <div className="h-[360px] w-full">
        <ResponsiveContainer
          width="100%"
          height="100%"
        >
          <ComposedChart
            data={chartData}
            margin={{
              top: 15,
              right: 20,
              left: 0,
              bottom: 10,
            }}
          >
            <CartesianGrid
              stroke="#233147"
              strokeDasharray="3 3"
              vertical={false}
            />

            <XAxis
              dataKey="Month"
              stroke="#94a3b8"
              tick={{ fontSize: 11 }}
            />

            <YAxis
              stroke="#94a3b8"
              tick={{ fontSize: 11 }}
              domain={[0, "auto"]}
              width={65}
            />

            <Tooltip
              contentStyle={{
                background: "#101a2b",
                border: "1px solid #334155",
                borderRadius: 12,
                color: "#e2e8f0",
              }}
            />

            <Legend />

            {hasIntervals && (
              <Area
                dataKey="Interval"
                name="P10–P90 interval"
                stroke="none"
                fill="#14b8a6"
                fillOpacity={0.16}
                connectNulls={false}
                isAnimationActive={false}
              />
            )}

            <Line
              dataKey="Point_Forecast"
              name="Selected point forecast"
              stroke="#2dd4bf"
              strokeWidth={2.5}
              dot={false}
              connectNulls={false}
            />

            {hasIntervals && (
              <Line
                dataKey="P50"
                name="Median demand"
                stroke="#a78bfa"
                strokeWidth={1.8}
                strokeDasharray="5 4"
                dot={false}
                connectNulls={false}
              />
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      <p className="mt-3 text-xs text-slate-400">
        {hasIntervals
          ? "Intervals are model-based uncertainty estimates, not guaranteed demand limits."
          : "Aggregate point forecasts are shown. Joint aggregate quantiles have not been estimated."}
      </p>
    </div>
  );
}
