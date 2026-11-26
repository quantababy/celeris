
export interface ForecastSummary {
  forecast_rows?: number;
  aggregate_rows?: number;
  candidate_rows?: number;
  candidate_count?: number;

  missing_point_forecasts?: number;
  missing_intervals?: number;
  unverified_intervals?: number;

  structural_zero_forecasts?: number;
  event_adjusted_forecasts?: number;

  selected_models?: Record<string, number>;
  quantile_methods?: Record<string, number>;

  submission_rows?: number;
  submission_valid?: boolean;

  submission_kind?: "official" | "preview";
}

export interface ForecastManifest {
  run_id: string;
  stage: string;
  status: string;

  started_at: string;
  finished_at?: string;
  duration_seconds?: number;

  ready_for_production: boolean;

  upstream_runs: Record<string, string>;

  summary: ForecastSummary;

  blockers: string[];
}

export interface ForecastRecord {
  Origin: string;
  Target_Date: string;

  SKU_ID: string;
  Region: string;
  Product_Family: string;

  Horizon: number;

  Point_Forecast: number | null;

  P10: number | null;
  P50: number | null;
  P90: number | null;

  Selected_Model: string | null;
  Quantile_Method: string;

  Selection_Level: string;

  Calibration_Observations: number;

  Uncertainty_Evidence_Status: string;
}

export interface ForecastSeries {
  Date: string;

  Series_Count: number;
  Available_Series: number;

  Point_Forecast: number | null;

  P10: number | null;
  P50: number | null;
  P90: number | null;
}

export interface ForecastDimensions {
  SKU_ID: string[];
  Region: string[];
  Product_Family: string[];
}

export interface ForecastFilters {
  run_id?: string;

  sku?: string;
  region?: string;
  family?: string;

  start?: string;
  end?: string;

  limit?: number;
  offset?: number;
}

export interface ForecastPage {
  total: number;
  limit: number;
  offset: number;

  items: ForecastRecord[];
}

export interface ForecastMetric {
  Model: string;

  coverage: number | null;
  wape: number | null;
  mae: number | null;
  rmse: number | null;

  smape: number | null;
  bias_pct: number | null;
}

export interface HierarchyRecord {
  Node_ID: string;
  Level: string;

  Target_Date: string;

  Point_Forecast: number | null;

  Bottom_Series_Count: number;
  Available_Series_Count: number;

  Coverage: number;
}
