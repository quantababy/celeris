
import type {
  ExceptionImpact,
  ExceptionSource,
  ExceptionStatus,
  ExceptionPriority,
} from "../types/exceptions";

export const SOURCE_LABELS: Record<
  ExceptionSource,
  string
> = {
  data_quality: "Data quality",
  demand_anomaly: "Demand anomalies",
  forecast: "Forecast",
  procurement: "Procurement",
  lifecycle: "Lifecycle",
  stockout: "Stockout",
};

export const STATUS_LABELS: Record<
  ExceptionStatus,
  string
> = {
  open: "Open",
  acknowledged: "Acknowledged",
  investigating: "Investigating",
  resolved: "Resolved",
};

export const PRIORITY_LABELS: Record<
  ExceptionPriority,
  string
> = {
  critical: "Critical",
  high: "High",
  medium: "Medium",
  review: "Review",
};

export const PRIORITY_STYLES: Record<
  ExceptionPriority,
  string
> = {
  critical:
    "border-red-500/30 bg-red-500/10 text-red-300",

  high:
    "border-orange-500/30 bg-orange-500/10 text-orange-300",

  medium:
    "border-amber-500/30 bg-amber-500/10 text-amber-300",

  review:
    "border-sky-500/30 bg-sky-500/10 text-sky-300",
};

export const STATUS_STYLES: Record<
  ExceptionStatus,
  string
> = {
  open: "text-sky-300",

  acknowledged: "text-violet-300",

  investigating: "text-amber-300",

  resolved: "text-teal-300",
};

export const ALLOWED_TRANSITIONS: Record<
  ExceptionStatus,
  ExceptionStatus[]
> = {
  open: ["acknowledged"],

  acknowledged: ["investigating", "open"],

  investigating: ["resolved", "acknowledged"],

  resolved: ["open"],
};

export function requiresTransitionNote(
  current: ExceptionStatus,
  target: ExceptionStatus,
): boolean {
  return (
    current === "resolved" ||
    target === "resolved"
  );
}

export function humanize(value: string): string {
  const normalized = value
    .replaceAll("_", " ")
    .trim();

  if (!normalized) return "Unknown";

  return (
    normalized[0].toUpperCase() +
    normalized.slice(1)
  );
}

export function formatNumber(
  value: number | null | undefined,
  maximumFractionDigits = 2,
): string {
  if (
    value === null ||
    value === undefined ||
    !Number.isFinite(value)
  ) {
    return "—";
  }

  return new Intl.NumberFormat("en-IN", {
    maximumFractionDigits,
  }).format(value);
}

export function formatImpact(
  impact: ExceptionImpact,
): string {
  if (!Number.isFinite(impact.value)) {
    return "—";
  }

  if (
    impact.unit === "currency" &&
    impact.currency
  ) {
    try {
      return new Intl.NumberFormat("en-IN", {
        style: "currency",

        currency: impact.currency,

        maximumFractionDigits: 2,
      }).format(impact.value);
    } catch {
      return (
        `${formatNumber(impact.value)} ` +
        impact.currency
      );
    }
  }

  if (impact.unit === "percent") {
    return `${formatNumber(impact.value)}%`;
  }

  if (impact.unit === "ratio") {
    return `${formatNumber(impact.value * 100)}%`;
  }

  return (
    `${formatNumber(impact.value)} ` +
    impact.unit
  );
}

export function formatTimestamp(
  value: string | null | undefined,
): string {
  if (!value) return "—";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) {
    return "—";
  }

  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",

    timeStyle: "short",
  }).format(date);
}

export function shortIdentifier(
  value: string | null | undefined,
  length = 12,
): string {
  if (!value) return "—";

  return value.length > length
    ? `${value.slice(0, length)}…`
    : value;
}

export function errorMessage(
  error: unknown,
): string {
  return error instanceof Error
    ? error.message
    : "An unexpected error occurred.";
}
