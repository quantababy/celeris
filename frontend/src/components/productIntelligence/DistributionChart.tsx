
import {
  BarChart,
  Bar,
  Cell,
  CartesianGrid,
  XAxis,
  YAxis,
  ResponsiveContainer,
  Tooltip,
} from "recharts";

import type {
  CountMap,
} from "../../types/productIntelligence";

interface Props {
  title: string;
  data: CountMap;
  description?: string;
}

const COLORS: Record<string, string> = {
  launch: "#60a5fa",
  growth: "#2dd4bf",
  mature: "#a78bfa",
  active: "#14b8a6",
  stable: "#38bdf8",
  decline: "#f59e0b",
  approaching_eol: "#f59e0b",
  post_eol: "#ef4444",
  unknown: "#64748b",

  dormant: "#64748b",
  emerging: "#60a5fa",
  intermittent: "#a78bfa",

  insufficient_evidence: "#94a3b8",
  unknown_history: "#94a3b8",
  sufficient_history: "#14b8a6",

  predecessor_supported: "#60a5fa",
  peer_supported: "#a78bfa",

  confirmed_stockout: "#ef4444",
  unconfirmed_stockout_signal: "#f59e0b",
  invalid_accounting: "#f97316",
  valid_non_stockout_accounting: "#14b8a6",
  no_accounting_evidence: "#64748b",
  structural: "#334155",

  high: "#ef4444",
  medium: "#f59e0b",
  review: "#60a5fa",
};

export default function DistributionChart({
  title,
  data,
  description,
}: Props) {
  const rows = Object.entries(data)
    .map(([key, value]) => ({
      key,

      name: key.replaceAll("_", " "),

      value,

      color: COLORS[key] ?? "#94a3b8",
    }))
    .sort((a, b) => b.value - a.value);

  const total = rows.reduce(
    (sum, row) => sum + row.value,
    0,
  );

  return (
    <section className="panel space-y-4 p-5">
      <div>
        <h2 className="font-semibold">
          {title}
        </h2>

        {description && (
          <p className="mt-1 text-xs text-slate-400">
            {description}
          </p>
        )}
      </div>

      {rows.length === 0 ? (
        <div className="flex h-40 items-center justify-center text-sm text-slate-500">
          No represented observations
        </div>
      ) : (
        <>
          <div
            style={{
              height: Math.max(
                200,
                rows.length * 40,
              ),
            }}
          >
            <ResponsiveContainer
              width="100%"
              height="100%"
            >
              <BarChart
                data={rows}
                layout="vertical"
                margin={{
                  left: 5,
                  right: 20,
                }}
              >
                <CartesianGrid
                  horizontal={false}
                  stroke="#233147"
                  strokeDasharray="3 4"
                />

                <XAxis
                  type="number"
                  allowDecimals={false}
                  stroke="#94a3b8"
                  tick={{ fontSize: 11 }}
                />

                <YAxis
                  type="category"
                  dataKey="name"
                  width={145}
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

                <Bar
                  dataKey="value"
                  name="Records"
                  maxBarSize={20}
                  radius={[0, 4, 4, 0]}
                >
                  {rows.map((row) => (
                    <Cell
                      key={row.key}
                      fill={row.color}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="border-t border-slate-800 pt-4">
            <div className="flex justify-between text-sm">
              <span className="text-slate-400">
                Represented total
              </span>

              <span className="font-semibold">
                {total.toLocaleString()}
              </span>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
