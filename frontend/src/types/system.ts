
export interface DatasetStatus {
  expected: number;
  found: number;
  files: string[];
  ready: boolean;
}

export interface ForecastWindow {
  start: string;
  end: string;
  horizon_months: number;
}

export interface HealthResponse {
  service: string;
  version: string;
  status: string;
  environment: string;
  timestamp: string;
  datasets: DatasetStatus;
  forecast_window: ForecastWindow;
}

export interface ApiError {
  detail: string;
}
