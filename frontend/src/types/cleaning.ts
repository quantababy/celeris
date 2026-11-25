
export interface CleaningArtifact {
  filename: string;
  path: string;
  size_bytes: number;
  sha256: string;
  rows: number | null;
  modified_at: string;
}

export interface CleaningAudit {
  total_issues: number;
  unique_rows_affected: number;

  by_rule: Record<string, number>;
  by_action: Record<string, number>;
  by_file: Record<string, number>;
  by_issue_type: Record<string, number>;
}

export interface CleaningSummary {
  raw_sales_rows?: number;
  retained_transactions?: number;
  removed_duplicates?: number;
  eligible_transactions?: number;
  unresolved_transactions?: number;
  monthly_demand_rows?: number;
  grid_rows?: number;
  price_references?: number;
  forecast_keys?: number;

  grid_status_counts?: Record<string, number>;
  financial_status_counts?: Record<string, number>;

  audit?: CleaningAudit;
}

export interface CleaningManifest {
  run_id: string;
  stage: string;
  status: string;

  ready_for_forecasting: boolean;

  started_at: string;
  finished_at: string;
  duration_seconds: number;

  preflight: {
    found_files: number;
    expected_files: number;
    missing_sources: string[];
    files: string[];
  };

  summary: CleaningSummary;

  blockers: string[];

  artifacts: Record<string, CleaningArtifact>;
}
