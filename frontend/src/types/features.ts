
export interface BacktestFold {
  origin: string;
  evaluation_rows: number;
  label_cutoff: string;
  maximum_horizon: number;
}

export interface FeatureSummary {
  training_rows?: number;
  training_partitions?: number;
  inference_rows?: number;
  feature_count?: number;
  macro_feature_count?: number;
  macro_relationships?: number;
  backtest_folds?: BacktestFold[];
}

export interface FeatureManifest {
  run_id: string;
  stage: string;
  status: string;

  started_at: string;
  finished_at: string;
  duration_seconds: number;

  upstream_run_id: string | null;
  cleaning_run_id: string | null;

  ready_for_training: boolean;
  summary: FeatureSummary;
  blockers: string[];
}

export interface RegisteredFeature {
  name: string;
  type: "numeric" | "categorical";
}

export interface FeatureRegistry {
  feature_count: number;
  features: RegisteredFeature[];
}

export interface DriverRelationship {
  Origin: string;
  Indicator: string;
  Lag: number;

  Demand_Transform: string;
  Indicator_Transform: string;

  Correlation: number | null;
  Absolute_Correlation: number | null;

  Pairs: number;
  P_Value: number | null;
  Adjusted_P_Value: number | null;

  Valid_Shifts: number;
  Selected: boolean;
}
