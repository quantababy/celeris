
import {
  BarChart,
  Bar,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from "recharts";

import type {
  ReportRow,
  ReportValue,
} from "../../types/productIntelligence";

interface Props {
  rows: ReportRow[];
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

export default function LifecycleExposureChart({
  rows,
}: Props) {
  const data = rows
    .map((row) => ({
      name:
        `${row.SKU_ID} / ${row.Region}`,

      complete: numeric(
        row.complete_forecast_units,
      ),

      nearTerm: numeric(
        row.near_term_forecast_units,
      ),

      postEol: numeric(
        row.post_eol_forecast_units,
      ),
    }))
    .sort(
      (a, b) =>
        (b.postEol ?? -1) -
        (a.postEol ?? -1),
    )
    .slice(0, 15);

  const unknownEol = data.filter(
    (item) => item.postEol === null,
  ).length;

  return (
    <section className="panel space-y-4 p-5">
      <div>
        <h2 className="font-semibold">
          Regional lifecycle forecast exposure
        </h2>

        <p className="mt-1 text-xs text-slate-400">
          Total, near-term and verified post-EOL
          forecast demand.
        </p>
      </div>

      {!data.length ? (
        <p className="py-8 text-center text-sm text-slate-500">
          No forecast exposure evidence available.
        </p>
      ) : (
        <div
          style={{
            height: Math.max(
              280,
              data.length * 60,
            ),
          }}
        >
          <ResponsiveContainer
            width="100%"
            height="100%"
          >
            <BarChart
              data={data}
              layout="vertical"
              margin={{
                left: 5,
                right: 25,
              }}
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

              <Legend />

              <Bar
                dataKey="complete"
                name="Total forecast"
                fill="#64748b"
                maxBarSize={13}
                radius={[0, 4, 4, 0]}
              />

              <Bar
                dataKey="nearTerm"
                name="Near-term demand"
                fill="#14b8a6"
                maxBarSize={13}
                radius={[0, 4, 4, 0]}
              />

              <Bar
                dataKey="postEol"
                name="Post-EOL demand"
                fill="#f59e0b"
                maxBarSize={13}
                radius={[0, 4, 4, 0]}
              />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {unknownEol > 0 && (
        <p className="text-xs text-amber-300">
          {unknownEol} displayed series have
          unavailable post-EOL evidence.
          Missing bars must not be interpreted
          as zero demand.
        </p>
      )}

      <p className="text-xs text-slate-500">
        Showing up to 15 series from the
        current report page, ordered by known
        post-EOL exposure. Near-term and post-EOL
        demand may overlap and are not additive.
      </p>
    </section>
  );
}
