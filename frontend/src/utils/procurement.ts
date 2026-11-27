
import type {
  ForecastSeries,
  ProcurementRecord,
} from "../types/procurement";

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
