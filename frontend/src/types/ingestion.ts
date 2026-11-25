
export interface ColumnProfile {
  name: string;
  raw_dtype: string;
  inferred_dtype: string;
  missing_count: number;
  missing_pct: number;
  blank_count: number;
  distinct_count: number;

  top_values: {
    value: string;
    count: number;
  }[];

  numeric_statistics?: Record<string, number>;
  date_formats?: Record<string, number>;
}

export interface DatasetProfile {
  filename: string;
  rows: number;
  columns: number;
  missing_cells: number;
  missing_pct: number;
  exact_duplicate_rows: number;
  duplicate_key_rows: number | null;
  column_profiles: ColumnProfile[];
}

export interface DatasetResult {
  name: string;
  registered: boolean;
  encoding: string;

  fingerprint: {
    filename: string;
    size_bytes: number;
    sha256: string;
    modified_at: string;
  };

  profile: DatasetProfile;

  validation: {
    structurally_valid: boolean;
    error_count: number;
    warning_count: number;
    errors: Record<string, unknown>[];
    warnings: Record<string, unknown>[];
  };
}

export interface IngestionReport {
  run_id: string;
  status: string;
  started_at: string;
  finished_at: string;
  duration_seconds: number;

  expected_files: number;
  found_files: number;

  missing_required_files: string[];
  datasets: DatasetResult[];

  failures: {
    filename: string;
    error_type: string;
    message: string;
  }[];

  summary: {
    profiled_files: number;
    failed_files: number;
    invalid_files: number;
    unregistered_files: number;
    total_rows: number;
    total_missing_cells: number;
    total_exact_duplicates: number;
  };
}
