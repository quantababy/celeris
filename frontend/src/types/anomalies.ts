export interface AnomalySummary {
  total_observations?: number;
  raw_statistical_flags?: number;
  monthly_anomalies?: number;
  quality_issues?: number;
  expected_patterns?: number;
  event_candidates?: number;
  confirmed_stockouts?: number;
  adjusted_observations?: number;
  unknown_demand_observations?: number;

  observed_units_comparable?: number | null;
  reconstructed_units_comparable?: number | null;
  net_demand_adjustment?: number | null;

  by_anomaly?: Record<string, number>;
  by_quality_anomaly?: Record<string, number>;
  by_resolution?: Record<string, number>;
  by_method?: Record<string, number>;
}

export interface AnomalyManifest {
  run_id: string;
  upstream_run_id: string | null;

  stage: string;
  status: string;

  started_at: string;
  finished_at: string;

  duration_seconds: number;

  ready_for_features: boolean;

  summary: AnomalySummary;

  blockers: string[];
}

export interface AnomalyRow {
  Date: string;
  SKU_ID: string;
  Region: string;

  Units_Observed: number | null;
  Demand_Unconstrained: number | null;
  Demand_Adjustment: number | null;

  final_anomaly: string | null;
  final_category: string | null;

  anomaly_score: number | null;
  severity: string | null;

  final_resolution: string;
  resolution_reason: string;
  final_evidence_codes: string;
  event_ids: string;

  demand_method: string;
}

export interface QualityAnomaly {
  issue_id: string;
  filename: string;
  row_reference: string;
  column: string | null;

  final_anomaly: string;
  anomaly_title: string;
  issue_type: string;
  final_resolution: string;

  before: string | null;
  after: string | null;

  resolution_reason: string;
}

export interface DemandPoint {
  Date: string;

  observed: number | null;
  unconstrained: number | null;

  grid_rows: number;
  unknown_rows: number;
  comparable_rows: number;
}

export interface PaginatedResponse<T> {
  total: number;
  limit: number;
  offset: number;
  rows: T[];
}

export interface AnomalyFilters {
  run_id?: string;
  sku?: string;
  region?: string;
  anomaly?: string;
  start?: string;
  end?: string;
  limit?: number;
  offset?: number;
}

export interface AnomalyDimensions {
  SKU_ID: string[];
  Region: string[];
}