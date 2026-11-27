
export type DemandSourceKind =
  | "baseline"
  | "direct_scenario"
  | "macro_scenario";

export type ProcurementPriority =
  | "high"
  | "medium"
  | "review"
  | "normal"
  | "unclassified";

export interface ForecastSeries {
  SKU_ID: string;
  Region: string;
}

export interface ProcurementBaseline {
  run_id: string;
  provisional: boolean;
  origin: string;
  start: string;
  end: string;
  series: ForecastSeries[];
  inventory_source: string;
  production_ready: boolean;
}

export interface DemandSource {
  kind: DemandSourceKind;
  baseline_run_id: string;
  scenario_id?: string;
}

export interface InventoryPosition {
  sku: string;
  region: string;
  as_of: string;
  on_hand: number;
  on_order: number;
  backorders: number;
}

export interface SupplierPolicy {
  lead_time_days: number;
  review_days: number;
  minimum_order_quantity: number;
  pack_size: number;
  maximum_order_quantity: number | null;
  unit_cost: number | null;
  currency: string | null;
}

export interface ManualSafetyStock {
  method: "manual";
  manual_units: number;
  evidence_reference: string;
}

export interface StatisticalSafetyStock {
  method: "normal_daily_error";
  service_level: number;
  daily_error_std: number;
  error_observations: number;
  evidence_reference: string;
}

export type SafetyStockPolicy =
  | ManualSafetyStock
  | StatisticalSafetyStock;

export interface ProcurementRecord {
  inventory: InventoryPosition;
  supplier: SupplierPolicy;
  safety_stock: SafetyStockPolicy;
}

export interface ProcurementPlanRequest {
  name: string;
  planning_date: string;
  source: DemandSource;
  records: ProcurementRecord[];
  input_reference: string;
  allow_provisional: boolean;
  compare_with_baseline: boolean;
}

export interface ProcurementSummary {
  inventory_records: number;
  available_recommendations: number;
  unavailable_recommendations: number;
  known_recommended_units: number;
  complete_recommended_units: number | null;
  high_priority_records: number;
  replenishment_records: number;
  known_estimated_cost_by_currency:
    Record<string, number>;
  costed_records: number;
  production_ready: boolean;
}

export interface ProcurementComparisonSummary {
  compared_records: number;
  known_comparisons: number;
  unknown_comparisons: number;
  known_delta_order_units: number;
  complete_delta_order_units: number | null;
  increased_order_records: number;
  decreased_order_records: number;
  risk_changed_records: number;
  known_delta_cost_by_currency:
    Record<string, number>;
}

export interface ProcurementManifest {
  plan_id: string;
  name: string;
  status: string;
  planning_date: string;

  source: DemandSource & {
    baseline_sha256: string;
    selected_sha256: string;
    origin: string;
    provisional: boolean;
  };

  inventory_source: {
    source: string;
    reference: string;
    planning_date: string;
    record_count: number;
    operational_inputs_verified: boolean;
    inventory_freshness_verified: boolean;
  };

  summary: ProcurementSummary;

  comparison_summary:
    ProcurementComparisonSummary | null;

  baseline_is_latest?: boolean;

  production_ready: boolean;
  automatic_purchase_order: boolean;
  duration_seconds: number;

  started_at: string;
  finished_at: string;

  warnings: string[];
}

export interface ProcurementRecommendation {
  sku: string;
  region: string;
  as_of: string;

  on_hand: number;
  on_order: number;
  backorders: number;

  lead_time_days: number;
  review_days: number;

  lead_time_demand: number | null;
  forecast_coverage: number;
  safety_stock: number;

  inventory_position: number;
  reorder_point: number | null;
  target_inventory: number | null;
  raw_order_quantity: number | null;

  recommended_units: number | null;
  unfulfilled_units: number | null;

  estimated_cost: number | null;
  currency: string | null;

  order_status: string;
  risk_status: string;
  priority: ProcurementPriority;

  physical_stock_gap: number | null;
  excess_inventory_position: number | null;
}

export interface ProcurementComparison {
  sku: string;
  region: string;
  as_of: string;

  baseline_order_units: number | null;
  scenario_order_units: number | null;

  delta_order_units: number | null;
  delta_order_pct: number | null;

  baseline_reorder_point: number | null;
  scenario_reorder_point: number | null;

  baseline_cost: number | null;
  scenario_cost: number | null;
  delta_cost: number | null;

  currency: string | null;

  baseline_priority: ProcurementPriority;
  scenario_priority: ProcurementPriority;

  baseline_status: string;
  scenario_status: string;

  risk_changed: boolean;
}

export interface ProcurementReport<T> {
  plan_id: string;
  report: string;
  total: number;
  limit: number;
  offset: number;
  items: T[];
}

export interface AvailableScenario {
  scenario_id: string;
  name: string;

  kind:
    | "direct_scenario"
    | "macro_scenario";

  baseline_run_id: string;
  finished_at: string | null;
  provisional: boolean;
  demand_delta_pct: number | null;
}

export interface AvailableScenarios {
  baseline_run_id: string;
  total: number;
  skipped_invalid: number;
  items: AvailableScenario[];
}