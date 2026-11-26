
export interface AnalyticsFilters {
  run_id?: string;
  sku?: string;
  region?: string;
  family?: string;
  start?: string;
  end?: string;
}

export interface PipelineStage {
  status: string;
  run_id: string | null;
  blockers: string[];
  finished_at: string | null;
}

export type PipelineStatus = Record<
  string,
  PipelineStage
>;

export interface AnalyticsDimensions {
  run_id: string;

  SKU_ID: string[];
  Region: string[];
  Product_Family: string[];

  start: string | null;
  end: string | null;
}

export interface DemandSummary {
  run_id: string;
  status: string;

  observations: number;

  sku_count: number;
  region_count: number;
  family_count: number;

  known_demand_rows: number;
  unknown_demand_rows: number;

  demand_coverage: number | null;

  observed_known_units: number | null;
  demand_known_units: number | null;
  complete_demand_units: number | null;

  net_demand_adjustment: number | null;

  adjustment_rows: number;
  anomaly_rows: number;
  confirmed_stockout_rows: number;

  start: string | null;
  end: string | null;
}

export interface DemandMonth {
  Date: string;

  observations: number;
  known_rows: number;
  unknown_rows: number;

  observed_known_units: number | null;
  demand_known_units: number | null;

  observed_units: number | null;
  demand_units: number | null;

  adjustment_units: number | null;
  anomaly_rows: number;
}

export interface Contribution {
  name: string;

  known_units: number | null;

  observations: number;
  known_rows: number;

  known_demand_share_pct: number | null;
  coverage: number | null;
}

export interface SeasonalityRecord {
  calendar_month: number;
  average_monthly_demand: number | null;
  complete_months: number;
  available_calendar_months: number;
}

export interface GrowthRecord {
  Date: string;

  total_rows: number;
  comparable_rows: number;

  current_units: number | null;
  previous_units: number | null;

  yoy_growth_pct: number | null;
  comparison_coverage: number | null;
}

export interface OutlookMonth {
  Date: string;

  forecast_units: number | null;

  series_count: number;
  available_series: number;

  P10: number | null;
  P90: number | null;
}

export interface Outlook {
  available: boolean;
  reason?: string;
  run_id?: string;
  provisional?: boolean;
  items: OutlookMonth[];
}

export interface AnalyticsResponse<T> {
  run_id: string;
  items: T[];
}
