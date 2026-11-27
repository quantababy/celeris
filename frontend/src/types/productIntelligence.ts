
export type ProductMode =
  | "lifecycle"
  | "stockouts";

export type CountMap = Record<string, number>;

export type ReportValue =
  | string
  | number
  | boolean
  | null;

export type ReportRow =
  Record<string, ReportValue>;

export interface ProductLineage {
  current: boolean;
  changed_stages: string[];
}

export interface ProductProvenance {
  cleaning_run_id: string;
  demand_run_id: string;
  feature_run_id?: string | null;
  forecast_run_id?: string | null;
  backtest_run_id?: string | null;
  provisional: boolean;
  production_ready: boolean;
}

export interface ForecastStatus {
  available: boolean;
  reason: string | null;
  run_id?: string;
  provisional?: boolean;
}

export interface ProductStatus {
  historical_available: boolean;
  forecast_manifest_available: boolean;
  cleaning_run_id: string | null;
  demand_run_id: string | null;

  latest_report: {
    run_id: string;
    status: string;
    as_of: string;
    finished_at: string;
    lineage: ProductLineage;
  } | null;

  source_artifacts_validated: boolean;
  blockers: string[];
  production_ready: boolean;
}

export interface LifecycleSummary {
  as_of: string;
  master_products: number;
  represented_products: number;
  represented_series: number;
  verified_master_products: number;
  master_metadata_confirmed: boolean;
  lifecycle_counts: CountMap;
  demand_behavior_counts: CountMap;
  transition_records: number;
  review_signals: number;
  high_priority_signals: number;
  production_ready: boolean;
}

export interface StockoutSummary {
  grid_rows: number;
  active_rows: number;
  structural_rows: number;
  known_demand_rows: number;
  unknown_demand_rows: number;
  demand_coverage: number | null;

  confirmed_stockout_rows: number;
  unconfirmed_stockout_rows: number;
  invalid_accounting_rows: number;
  no_accounting_evidence_rows: number;
  valid_accounting_rows: number;
  reconciled_accounting_rows: number;

  comparable_demand_rows: number;

  observed_comparable_units: number | null;
  unconstrained_comparable_units: number | null;

  net_demand_adjustment: number | null;
  accounting_net_adjustment: number | null;
  positive_accounting_adjustments: number | null;
  negative_accounting_adjustments: number | null;

  accounting_lost_sales_units: number | null;
  accounting_backordered_units: number | null;
  accounting_carried_in_units: number | null;

  lost_sales_coverage_verified: boolean;

  stockout_probability: number | null;

  category_counts: CountMap;
  production_ready: boolean;
}

export interface ExposureSummary {
  represented_series: number;
  verified_lifecycle_series: number;

  known_forecast_units: number | null;
  complete_forecast_units: number | null;

  known_post_eol_units: number | null;
  complete_post_eol_units: number | null;

  post_eol_evaluable_series: number;
  positive_post_eol_series: number;
  review_series: number;
  forecast_coverage: number;
}

export interface ColdstartSummary {
  represented_series: number;
  coldstart_status_counts: CountMap;
  coldstart_selected_rows: number;
  review_series: number;
  confidence_calibrated: boolean;
}

export interface ProductSummary {
  lifecycle: LifecycleSummary;
  stockouts: StockoutSummary;
  forecast_exposure: ExposureSummary | null;
  coldstart_evidence: ColdstartSummary | null;
  forecast_status: ForecastStatus;

  review: {
    total_signals: number;
    affected_series: number;
    priority_counts: CountMap;
    signal_counts: CountMap;
  };

  provenance: ProductProvenance;
  production_ready: boolean;
  automatic_actions: boolean;
}

export interface ProductManifest {
  run_id: string;
  stage: string;
  status: string;
  as_of: string;
  provenance: ProductProvenance;
  forecast_status: ForecastStatus;
  summary: ProductSummary;
  started_at: string;
  finished_at: string;
  duration_seconds: number;
  warnings: string[];
  production_ready: boolean;
  automatic_actions: boolean;

  artifacts: Record<
    string,
    {
      path: string;
      sha256: string;
      rows?: number;
    }
  >;
}

export interface SummaryResponse {
  run_id: string;
  as_of: string;
  provenance: ProductProvenance;
  lineage: ProductLineage;
  summary: ProductSummary;
  forecast_status: ForecastStatus;
  production_ready: boolean;
}

export interface ProductDimensions {
  run_id: string;
  lineage: ProductLineage;
  skus: string[];
  regions: string[];

  series: {
    SKU_ID: string;
    Region: string;
  }[];
}

export interface ProductRunRequest {
  allow_provisional: boolean;
  include_forecast: boolean;
  demand_run_id?: string;
}

export type LifecycleReport =
  | "products"
  | "portfolio"
  | "transitions"
  | "exposure"
  | "coldstart"
  | "review";

export type StockoutReport =
  | "monthly"
  | "series"
  | "records"
  | "review";

export interface ReportQuery {
  run_id: string;
  allow_stale: boolean;
  limit: number;
  offset: number;

  sku?: string;
  region?: string;
  priority?: string;
  category?: string;
}

export interface ProductReportResponse {
  run_id: string;
  report: string;
  lineage: ProductLineage;
  total: number;
  limit: number;
  offset: number;
  items: ReportRow[];
}

export interface ReportColumn {
  key: string;
  label: string;

  format?:
    | "number"
    | "percent"
    | "ratio"
    | "date"
    | "status";
}
