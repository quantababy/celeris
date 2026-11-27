
import { Trash2 } from "lucide-react";

import type {
  ForecastSeries,
  ProcurementRecord,
  InventoryPosition,
  SupplierPolicy,
  SafetyStockPolicy,
} from "../../types/procurement";

interface NumberFieldProps {
  label: string;
  value: number | null;
  onChange: (value: number) => void;
  min?: number;
  max?: number;
  step?: number;
  optional?: boolean;
  onClear?: () => void;
}

function NumberField({
  label,
  value,
  onChange,
  min = 0,
  max = 2147483647,
  step = 1,
  optional = false,
  onClear,
}: NumberFieldProps) {
  return (
    <label className="block space-y-2">
      <span className="text-xs text-slate-400">
        {label}
      </span>

      <input
        type="number"
        min={min}
        max={max}
        step={step}
        value={
          value === null ||
          !Number.isFinite(value)
            ? ""
            : value
        }
        required={!optional}
        onChange={(event) => {
          const raw = event.target.value;

          if (raw === "" && optional) {
            onClear?.();
            return;
          }

          onChange(
            raw === ""
              ? Number.NaN
              : Number(raw),
          );
        }}
        className="filter-input w-full"
      />
    </label>
  );
}

interface Props {
  record: ProcurementRecord;
  series: ForecastSeries[];
  index: number;
  onChange: (
    record: ProcurementRecord,
  ) => void;
  onRemove: () => void;
  removable: boolean;
}

export function createInventoryRecord(
  date: string,
  series?: ForecastSeries,
): ProcurementRecord {
  return {
    inventory: {
      sku: series?.SKU_ID ?? "",
      region: series?.Region ?? "",
      as_of: date,

      on_hand: Number.NaN,
      on_order: Number.NaN,
      backorders: Number.NaN,
    },

    supplier: {
      lead_time_days: Number.NaN,
      review_days: Number.NaN,
      minimum_order_quantity: Number.NaN,
      pack_size: Number.NaN,

      maximum_order_quantity: null,
      unit_cost: null,
      currency: null,
    },

    safety_stock: {
      method: "manual",
      manual_units: Number.NaN,
      evidence_reference: "",
    },
  };
}

export default function InventoryInputEditor({
  record,
  series,
  index,
  onChange,
  onRemove,
  removable,
}: Props) {
  const inventory = record.inventory;
  const supplier = record.supplier;
  const safety = record.safety_stock;

  const skus = Array.from(
    new Set(
      series.map((item) => item.SKU_ID),
    ),
  ).sort();

  const regions = Array.from(
    new Set(
      series
        .filter(
          (item) =>
            item.SKU_ID === inventory.sku,
        )
        .map((item) => item.Region),
    ),
  ).sort();

  function updateInventory(
    patch: Partial<InventoryPosition>,
  ) {
    onChange({
      ...record,
      inventory: {
        ...inventory,
        ...patch,
      },
    });
  }

  function updateSupplier(
    patch: Partial<SupplierPolicy>,
  ) {
    onChange({
      ...record,
      supplier: {
        ...supplier,
        ...patch,
      },
    });
  }

  function updateSafety(
    updated: SafetyStockPolicy,
  ) {
    onChange({
      ...record,
      safety_stock: updated,
    });
  }

  const position =
    inventory.on_hand +
    inventory.on_order -
    inventory.backorders;

  return (
    <section className="space-y-5 rounded-xl border border-slate-800 bg-slate-900/40 p-4">
      <div className="flex items-center justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-teal-400">
            Inventory record {index + 1}
          </p>

          <p className="mt-1 text-xs text-slate-500">
            Snapshot: {inventory.as_of}
          </p>
        </div>

        <button
          type="button"
          disabled={!removable}
          aria-label={`Remove inventory record ${index + 1}`}
          onClick={onRemove}
          className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-red-400 disabled:opacity-30"
        >
          <Trash2 size={17} />
        </button>
      </div>

      <div className="grid gap-3 md:grid-cols-2">
        <label className="space-y-2">
          <span className="text-xs text-slate-400">
            SKU
          </span>

          <select
            value={inventory.sku}
            onChange={(event) => {
              const sku = event.target.value;

              updateInventory({
                sku,
                region: "",
              });
            }}
            className="filter-input w-full"
          >
            <option value="">
              Select SKU
            </option>

            {skus.map((sku) => (
              <option key={sku} value={sku}>
                {sku}
              </option>
            ))}
          </select>
        </label>

        <label className="space-y-2">
          <span className="text-xs text-slate-400">
            Region
          </span>

          <select
            value={inventory.region}
            onChange={(event) =>
              updateInventory({
                region: event.target.value,
              })
            }
            className="filter-input w-full"
          >
            <option value="">
              Select region
            </option>

            {regions.map((region) => (
              <option
                key={region}
                value={region}
              >
                {region}
              </option>
            ))}
          </select>
        </label>
      </div>

      <div className="space-y-3">
        <h3 className="text-sm font-medium">
          Inventory snapshot
        </h3>

        <div className="grid gap-3 md:grid-cols-3">
          <NumberField
            label="Usable on-hand stock"
            value={inventory.on_hand}
            onChange={(value) =>
              updateInventory({
                on_hand: value,
              })
            }
          />

          <NumberField
            label="Eligible inbound orders"
            value={inventory.on_order}
            onChange={(value) =>
              updateInventory({
                on_order: value,
              })
            }
          />

          <NumberField
            label="Backorders"
            value={inventory.backorders}
            onChange={(value) =>
              updateInventory({
                backorders: value,
              })
            }
          />
        </div>

        <div className="flex justify-between rounded-lg bg-slate-950/60 p-3">
          <span className="text-sm text-slate-400">
            Net inventory position
          </span>

          <span className="font-semibold text-teal-400">
            {Number.isFinite(position)
              ? position.toLocaleString()
              : "—"}
          </span>
        </div>
      </div>

      <div className="space-y-3 border-t border-slate-800 pt-4">
        <h3 className="text-sm font-medium">
          Supplier constraints
        </h3>

        <div className="grid gap-3 md:grid-cols-3">
          <NumberField
            label="Lead time (days)"
            min={1}
            max={365}
            value={supplier.lead_time_days}
            onChange={(value) =>
              updateSupplier({
                lead_time_days: value,
              })
            }
          />

          <NumberField
            label="Additional coverage (days)"
            max={180}
            value={supplier.review_days}
            onChange={(value) =>
              updateSupplier({
                review_days: value,
              })
            }
          />

          <NumberField
            label="Minimum order quantity"
            value={
              supplier.minimum_order_quantity
            }
            onChange={(value) =>
              updateSupplier({
                minimum_order_quantity: value,
              })
            }
          />

          <NumberField
            label="Pack size"
            min={1}
            value={supplier.pack_size}
            onChange={(value) =>
              updateSupplier({
                pack_size: value,
              })
            }
          />

          <NumberField
            label="Maximum order (optional)"
            min={1}
            optional
            value={
              supplier.maximum_order_quantity
            }
            onChange={(value) =>
              updateSupplier({
                maximum_order_quantity: value,
              })
            }
            onClear={() =>
              updateSupplier({
                maximum_order_quantity: null,
              })
            }
          />

          <NumberField
            label="Unit cost (optional)"
            step={0.01}
            max={1000000000}
            optional
            value={supplier.unit_cost}
            onChange={(value) =>
              updateSupplier({
                unit_cost: value,
              })
            }
            onClear={() =>
              updateSupplier({
                unit_cost: null,
                currency: null,
              })
            }
          />
        </div>

        <label className="block max-w-xs space-y-2">
          <span className="text-xs text-slate-400">
            Cost currency
          </span>

          <input
            value={supplier.currency ?? ""}
            disabled={supplier.unit_cost === null}
            maxLength={3}
            placeholder="ISO code, e.g. INR"
            onChange={(event) =>
              updateSupplier({
                currency:
                  event.target.value
                    .toUpperCase()
                    .trim() || null,
              })
            }
            className="filter-input w-full disabled:opacity-40"
          />
        </label>
      </div>

      <div className="space-y-3 border-t border-slate-800 pt-4">
        <h3 className="text-sm font-medium">
          Safety stock policy
        </h3>

        <select
          aria-label="Safety stock calculation method"
          value={safety.method}
          onChange={(event) => {
            if (
              event.target.value === "manual"
            ) {
              updateSafety({
                method: "manual",
                manual_units: Number.NaN,
                evidence_reference: "",
              });
            } else {
              updateSafety({
                method: "normal_daily_error",
                service_level: Number.NaN,
                daily_error_std: Number.NaN,
                error_observations: Number.NaN,
                evidence_reference: "",
              });
            }
          }}
          className="filter-input w-full"
        >
          <option value="manual">
            Planner-specified buffer
          </option>

          <option value="normal_daily_error">
            Normal daily forecast error
          </option>
        </select>

        {safety.method === "manual" ? (
          <NumberField
            label="Safety stock units"
            value={safety.manual_units}
            onChange={(value) =>
              updateSafety({
                ...safety,
                manual_units: value,
              })
            }
          />
        ) : (
          <div className="grid gap-3 md:grid-cols-3">
            <NumberField
              label="Service-level assumption (%)"
              min={50}
              max={99.9}
              step={0.1}
              value={
                safety.service_level * 100
              }
              onChange={(value) =>
                updateSafety({
                  ...safety,
                  service_level: value / 100,
                })
              }
            />

            <NumberField
              label="Daily error standard deviation"
              step={0.01}
              value={safety.daily_error_std}
              onChange={(value) =>
                updateSafety({
                  ...safety,
                  daily_error_std: value,
                })
              }
            />

            <NumberField
              label="Daily error observations"
              min={30}
              value={safety.error_observations}
              onChange={(value) =>
                updateSafety({
                  ...safety,
                  error_observations: value,
                })
              }
            />
          </div>
        )}

        <label className="block space-y-2">
          <span className="text-xs text-slate-400">
            Safety stock evidence or rationale
          </span>

          <textarea
            value={safety.evidence_reference}
            rows={2}
            maxLength={1000}
            placeholder="Specify the basis of the inventory buffer."
            onChange={(event) =>
              updateSafety({
                ...safety,
                evidence_reference:
                  event.target.value,
              })
            }
            className="filter-input w-full"
          />
        </label>

        <p className="text-xs leading-relaxed text-slate-500">
          Service levels are assumptions, not verified
          inventory performance. Daily error estimates
          must not be fabricated from monthly P10/P90
          forecasts.
        </p>
      </div>
    </section>
  );
}
