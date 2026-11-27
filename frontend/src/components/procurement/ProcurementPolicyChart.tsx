
import {
  BarChart,
  Bar,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  ReferenceLine,
} from "recharts";

import type {
  ProcurementRecommendation,
} from "../../types/procurement";

interface Props {
  record: ProcurementRecommendation | null;
}

function format(
  value: number | null,
) {
  return value == null
    ? "Unavailable"
    : value.toLocaleString(undefined, {
        maximumFractionDigits: 2,
      });
}

export default function ProcurementPolicyChart({
  record,
}: Props) {
  if (!record) {
    return (
      <div className="flex h-72 items-center justify-center text-sm text-slate-500">
        Select a recommendation to inspect its inventory policy.
      </div>
    );
  }

  const rows = [
    {
      name: "Physical inventory",
      value: record.on_hand,
      color: "#64748b",
    },
    {
      name: "Inventory position",
      value: record.inventory_position,
      color: "#94a3b8",
    },
    {
      name: "Lead-time demand",
      value: record.lead_time_demand,
      color: "#60a5fa",
    },
    {
      name: "Reorder threshold",
      value: record.reorder_point,
      color: "#f59e0b",
    },
    {
      name: "Target inventory",
      value: record.target_inventory,
      color: "#14b8a6",
    },
    {
      name: "Position after order",
      value:
        record.recommended_units === null
          ? null
          : record.inventory_position +
            record.recommended_units,
      color: "#a78bfa",
    },
  ];

  return (
    <div className="space-y-5">
      <div>
        <h3 className="font-semibold">
          {record.sku} / {record.region}
        </h3>

        <p className="mt-1 text-xs text-slate-400">
          Inventory policy and replenishment exposure
        </p>
      </div>

      <div className="h-[340px]">
        <ResponsiveContainer
          width="100%"
          height="100%"
        >
          <BarChart
            data={rows}
            layout="vertical"
            margin={{
              left: 10,
              right: 25,
              top: 10,
              bottom: 10,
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
              width={135}
              stroke="#94a3b8"
              tick={{ fontSize: 11 }}
            />

            <ReferenceLine
              x={0}
              stroke="#64748b"
            />

            <Tooltip
              contentStyle={{
                background: "#101a2b",
                border: "1px solid #334155",
                borderRadius: 12,
              }}
              cursor={{
                fill: "#334155",
                opacity: 0.2,
              }}
            />

            <Bar
              dataKey="value"
              name="Units"
              radius={[0, 5, 5, 0]}
              maxBarSize={25}
            >
              {rows.map((row) => (
                <Cell
                  key={row.name}
                  fill={row.color}
                />
              ))}
            </Bar>
          </BarChart>
        </ResponsiveContainer>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        {[
          {
            label: "Physical-stock exposure",
            value: record.physical_stock_gap,
          },
          {
            label: "Unfulfilled requirement",
            value: record.unfulfilled_units,
          },
          {
            label: "Excess inventory position",
            value: record.excess_inventory_position,
          },
        ].map((item) => (
          <div
            key={item.label}
            className="rounded-lg bg-slate-900/60 p-3"
          >
            <p className="text-xs text-slate-400">
              {item.label}
            </p>

            <p className="mt-2 font-semibold">
              {format(item.value)}
            </p>
          </div>
        ))}
      </div>

      {rows.some(
        (row) => row.value === null,
      ) && (
        <p className="text-xs text-amber-300">
          Some policy quantities are unavailable.
          Missing values are not treated as zero.
        </p>
      )}

      <p className="text-xs text-slate-500">
        Inventory position after order is not projected
        physical inventory. Actual inbound delivery
        timing remains unverified.
      </p>
    </div>
  );
}
