
import type {
  ScenarioImpact,
} from "./scenario";

export interface EconomicIndicator {
  indicator: string;
  lead_months: number;
  available_months: string[];
}

export interface MacroBaseline {
  run_id: string;
  origin: string;
  provisional: boolean;
  indicators: EconomicIndicator[];
  method: string;
  production_ready: boolean;
}

export interface MacroShock {
  shock_id: string;
  indicator: string;
  operation: "percentage" | "absolute";
  magnitude: number;
  start: string;
  end: string;
  rationale: string;
}

export interface MacroScenarioRequest {
  name: string;
  baseline_run_id: string;
  origin: string;
  shocks: MacroShock[];
  allow_provisional: boolean;
}

export interface ParityReport {
  passed: boolean;
  rows: number;
  compared_rows: number;
  maximum_absolute_error: number | null;
}

export interface MacroScenarioManifest {
  scenario_id: string;
  name: string;
  status: string;
  method: string;

  baseline_run_id: string;
  baseline_provisional: boolean;
  model_run_id: string;

  production_ready: boolean;

  summary: ScenarioImpact & {
    assumption_count: number;
  };

  changed_features: string[];

  model_response_counts: Record<
    string,
    number
  >;

  ml_parity: ParityReport;
  ensemble_parity: ParityReport;

  warnings: string[];

  duration_seconds: number;

  definition: MacroScenarioRequest;
}

export interface MacroSensitivity {
  shock_id: string;
  name: string;
  operation: "percentage" | "absolute";
  magnitude: number;

  marginal_impact_units: number | null;
  marginal_impact_pct: number | null;
  absolute_impact_units: number | null;
}
