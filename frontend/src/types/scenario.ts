
export interface ScenarioScope {
  sku?: string;
  region?: string;
  family?: string;
  start?: string;
  end?: string;
}

export interface DemandShock {
  shock_id: string;
  name: string;
  percentage: number;
  scope: ScenarioScope;
  rationale: string;
}

export interface ScenarioRequest {
  name: string;
  baseline_run_id: string;
  shocks: DemandShock[];
  allow_overlap: boolean;
  allow_provisional: boolean;
}

export interface ScenarioBaseline {
  run_id: string;
  provisional: boolean;

  start: string | null;
  end: string | null;

  SKU_ID: string[];
  Region: string[];
  Product_Family: string[];
}

export interface ScenarioImpact {
  rows: number;
  known_rows: number;
  unknown_rows: number;

  coverage: number | null;
  affected_rows: number;

  baseline_known_units: number | null;
  scenario_known_units: number | null;

  known_delta_units: number | null;

  baseline_units: number | null;
  scenario_units: number | null;

  delta_units: number | null;
  delta_pct: number | null;
}

export interface ScenarioManifest {
  scenario_id: string;
  name: string;
  status: string;
  method: string;

  baseline_run_id: string;
  baseline_provisional: boolean;
  baseline_is_latest?: boolean;

  production_ready: boolean;

  duration_seconds: number;

  definition: ScenarioRequest;

  summary: ScenarioImpact & {
    assumption_count: number;
  };

  shock_reports: {
    shock_id: string;
    matched_rows: number;
    affected_rows: number;
    protected_rows: number;
    percentage: number;
  }[];

  warnings: string[];
}

export interface ScenarioMonth
  extends ScenarioImpact {
  Target_Date: string;
}

export interface ScenarioFamily
  extends ScenarioImpact {
  Product_Family: string;
}

export interface ScenarioRegion
  extends ScenarioImpact {
  Region: string;
}

export interface ScenarioSensitivity {
  shock_id: string;
  name: string;
  percentage: number;
  marginal_impact_units: number | null;
  marginal_impact_pct: number | null;
  absolute_impact_units: number | null;
}

export interface ScenarioReport<T> {
  scenario_id: string;
  report: string;
  total: number;
  limit: number;
  offset: number;
  items: T[];
}
