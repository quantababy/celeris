
import {
  ComposedChart,
  Area,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  Legend,
} from "recharts";

import type {
  DemandMonth,
  OutlookMonth,
} from "../../types/analytics";

interface Props {
  history: DemandMonth[];
  forecast: OutlookMonth[];
  provisional?: boolean;
}

interface TimelineRow {
  month: string;
  observed: number | null;
  demand: number | null;
  knownDemand: number | null;
  forecast: number | null;
  interval: [number, number] | null;
  unknownRows: number | null;
}

export default function DemandTimeline({
  history,
  forecast,
  provisional = false,
}: Props) {
  const timeline = new Map<
    string,
    TimelineRow
  >();

  for (const row of history) {
    const month = row.Date.slice(0, 7);

    timeline.set(month, {
      month,

      observed: row.observed_units,
      demand: row.demand_units,
      knownDemand: row.demand_known_units,

      forecast: null,
      interval: null,

      unknownRows: row.unknown_rows,
    });
  }

  for (const row of forecast) {
    const month = row.Date.slice(0, 7);

    timeline.set(month, {
      month,

      observed: null,
      demand: null,
      knownDemand: null,

      forecast: row.forecast_units,

      interval:
        row.P10 !== null &&
        row.P90 !== null
          ? [row.P10, row.P90]
          : null,

      unknownRows: null,
    });
  }

  const data = Array.from(
    timeline.values(),
  ).sort((a, b) =>
    a.month.localeCompare(b.month),
  );

  if (!data.length) {
    return (
      <div className="flex h-80 items-center justify-center text-sm text-slate-500">
        No demand observations available.
      </div>
    );
  }

  return (
    <div>
      <div className="h-[380px] w-full">
        <ResponsiveContainer
          width="100%"
          height="100%"
        >
          <ComposedChart
            data={data}
            margin={{
              top: 15,
              right: 20,
              left: 5,
              bottom: 10,
            }}
          >
            <CartesianGrid
              stroke="#233147"
              strokeDasharray="3 4"
              vertical={false}
            />

            <XAxis
              dataKey="month"
              stroke="#94a3b8"
              tick={{ fontSize: 11 }}
              minTickGap={35}
            />

            <YAxis
              stroke="#94a3b8"
              tick={{ fontSize: 11 }}
              domain={[0, "auto"]}
              width={70}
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

            <Area
              dataKey="interval"
              name="P10–P90"
              stroke="none"
              fill="#a78bfa"
              fillOpacity={0.13}
              connectNulls={false}
              isAnimationActive={false}
            />

            <Line
              dataKey="observed"
              name="Observed units"
              stroke="#94a3b8"
              strokeWidth={1.5}
              dot={false}
              connectNulls={false}
            />

            <Line
              dataKey="knownDemand"
              name="Known demand subtotal"
              stroke="#f59e0b"
              strokeDasharray="3 4"
              strokeWidth={1}
              dot={false}
              connectNulls={false}
            />

            <Line
              dataKey="demand"
              name="Complete unconstrained demand"
              stroke="#2dd4bf"
              strokeWidth={2.4}
              dot={false}
              connectNulls={false}
            />

            <Line
              dataKey="forecast"
              name="Selected point forecast"
              stroke="#a78bfa"
              strokeWidth={2.4}
              dot={false}
              connectNulls={false}
            />

            {forecast.length > 0 && (
              <ReferenceLine
                x={forecast[0].Date.slice(0, 7)}
                stroke="#f59e0b"
                strokeDasharray="4 4"
                label={{
                  value: "Forecast start",
                  fill: "#f59e0b",
                  fontSize: 10,
                }}
              />
            )}
          </ComposedChart>
        </ResponsiveContainer>
      </div>

      <div className="mt-3 space-y-2 text-xs text-slate-400">
        <p>
          Gaps indicate unavailable complete totals.
          Known subtotals may exclude unknown
          demand observations.
        </p>

        {provisional && (
          <p className="text-amber-300">
            Future forecasts are provisional
            and are not approved for production.
          </p>
        )}
      </div>
    </div>
  );
}
