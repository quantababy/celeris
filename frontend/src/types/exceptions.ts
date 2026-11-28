
export type ExceptionSource =
  | "data_quality"
  | "demand_anomaly"
  | "forecast"
  | "procurement"
  | "lifecycle"
  | "stockout";

export type ExceptionStatus =
  | "open"
  | "acknowledged"
  | "investigating"
  | "resolved";

export type ExceptionPriority =
  | "critical"
  | "high"
  | "medium"
  | "review";

export type EvidenceStatus =
  | "verified"
  | "unverified"
  | "provisional";

export type SourceCoverageStatus =
  | "collected"
  | "unavailable"
  | "disabled"
  | "not_selected";

export interface ExceptionSession {
  actor: string;
  role: string;
  authentication_mode: string;
  production_ready: boolean;
  automatic_actions: boolean;
}

export interface ExceptionServiceStatus {
  collection_running: boolean;
  publication_available: boolean;
  latest_publication_id: string | null;
  workflow_storage_available: boolean;
  upstream_currentness_verified: boolean;
  production_ready: boolean;
  automatic_actions: boolean;
}

export interface ExceptionSourceCoverage {
  source: ExceptionSource;
  status: SourceCoverageStatus;
  reason: string | null;
  run_id: string | null;
  source_rows: number | null;
  emitted_signals: number | null;
  skipped_rows: number | null;
  provisional: boolean | null;
}

export interface ExceptionCoverageGap {
  source: ExceptionSource | null;
  reason: string;
}

export interface ExceptionSummary {
  total_cases: number;
  active_cases: number;
  recurrence_pending: number;
  latest_publication_cases: number;
  historical_only_cases: number;
  active_critical: number;
  active_high: number;

  status_counts: Record<ExceptionStatus, number>;

  source_counts: Partial<
    Record<ExceptionSource, number>
  >;

  latest_publication_id: string | null;
  publication_available: boolean;

  source_coverage: ExceptionSourceCoverage[] | null;

  coverage_gaps: ExceptionCoverageGap[] | null;

  upstream_currentness_verified: boolean;
  production_ready: boolean;
  automatic_actions: boolean;
}

export interface ExceptionCase {
  exception_id: string;
  group_id: string;

  source: ExceptionSource;
  signal: string;

  sku: string | null;
  region: string | null;

  priority: ExceptionPriority;
  status: ExceptionStatus;

  owner: string | null;
  version: number;

  first_seen_at: string;
  last_seen_at: string;
  first_run_id: string;
  latest_run_id: string;

  observation_count: number;
  recurrence_pending: 0 | 1;
  updated_at: string;
}

export interface ExceptionScope {
  sku: string | null;
  region: string | null;
  family: string | null;

  period_start: string | null;
  period_end: string | null;

  entity_reference: string | null;
}

export interface ExceptionEvidence {
  source: ExceptionSource;
  run_id: string;
  artifact: string;
  artifact_sha256: string;
  record_reference: string;

  status: EvidenceStatus;
  provisional: boolean;
}

export interface ExceptionImpact {
  metric: string;
  value: number;
  unit: string;
  currency: string | null;
}

export interface ExceptionObservation {
  exception_id: string;
  group_id: string;

  source: ExceptionSource;
  signal: string;

  title: string;
  description: string;

  scope: ExceptionScope;

  severity: string;
  priority: ExceptionPriority;

  status: ExceptionStatus;
  evidence_status: EvidenceStatus;

  evidence: ExceptionEvidence[];
  impacts: ExceptionImpact[];

  recommended_review: string;
  automatic_action: boolean;
}

export interface ExceptionCaseDetail {
  case: ExceptionCase;
  observation: ExceptionObservation;
}

export type ExceptionEventType =
  | "created"
  | "observed"
  | "recurrence_detected"
  | "status_changed"
  | "owner_changed"
  | "note_added";

export interface ExceptionAuditEvent {
  event_id: number;
  exception_id: string;
  event_type: ExceptionEventType;
  actor: string;

  previous_status: ExceptionStatus | null;
  new_status: ExceptionStatus | null;

  case_version: number;
  run_id: string | null;

  details: Record<string, unknown>;

  created_at: string;
}

export interface ExceptionObservationRecord {
  run_id: string;
  observed_at: string;
  evidence_sha256: string;
  observation: ExceptionObservation;
}

export interface ExceptionPublication {
  schema_version: number;
  content_sha256: string;

  collection_started_at: string;
  collection_finished_at: string;

  production_ready: boolean;
  automatic_actions: boolean;
}

export interface ExceptionAnalyticalSummary {
  input_signals: number;
  unique_exceptions: number;
  exception_groups: number;

  priority_counts: Partial<
    Record<ExceptionPriority, number>
  >;

  source_counts: Partial<
    Record<ExceptionSource, number>
  >;

  configured_sources?: number;
  collected_sources?: number;
  complete_source_availability?: boolean;
  source_coverage_verified?: boolean;

  production_ready: boolean;
  automatic_actions: boolean;
}

export interface ExceptionRun {
  run_id: string;
  created_at: string;
  payload_sha256: string;

  summary: ExceptionAnalyticalSummary | null;
  publication: ExceptionPublication | null;
  source_coverage: ExceptionSourceCoverage[] | null;
}

export interface ExceptionRunVerification {
  run_id: string;
  observations_verified: number;
  payload_sha256: string;

  integrity_verified: boolean;
  upstream_currentness_verified: boolean;
  production_ready: boolean;
}

export interface ExceptionRunRequest {
  allow_provisional: boolean;
  procurement_plan_id?: string | null;
}

export interface ExceptionRunResult {
  run_id: string;
  idempotent: boolean;

  created_cases: number;
  observed_cases: number;
  recurrences_detected: number;

  analytical_summary: ExceptionAnalyticalSummary;

  source_coverage: ExceptionSourceCoverage[];
  coverage_gaps: ExceptionCoverageGap[];

  content_sha256: string;

  production_ready: boolean;
  automatic_actions: boolean;
}

export interface ExceptionTransitionRequest {
  target_status: ExceptionStatus;
  expected_version: number;
  note?: string | null;
}

export interface ExceptionAssignmentRequest {
  owner: string | null;
  expected_version: number;
}

export interface ExceptionNoteRequest {
  text: string;
  expected_version: number;
}

export interface ExceptionFilters {
  status?: ExceptionStatus;
  source?: ExceptionSource;
  priority?: ExceptionPriority;

  sku?: string;
  region?: string;

  limit?: number;
  offset?: number;
}

export interface PaginationRequest {
  limit?: number;
  offset?: number;
}

export interface PaginatedResponse<T> {
  total: number;
  limit: number;
  offset: number;
  items: T[];
}
