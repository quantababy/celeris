
import {
  ChevronLeft,
  ChevronRight,
  LoaderCircle,
} from "lucide-react";

import type {
  ReportColumn,
  ReportValue,
  ProductReportResponse,
} from "../../types/productIntelligence";

interface Props {
  title: string;
  columns: ReportColumn[];
  data?: ProductReportResponse;
  loading?: boolean;
  error?: string;
  offset: number;
  limit: number;
  onPage: (offset: number) => void;
}

function renderValue(
  value: ReportValue | undefined,
  column: ReportColumn,
) {
  if (value === null || value === undefined) {
    return (
      <span className="text-slate-500">
        —
      </span>
    );
  }

  if (column.format === "status") {
    const raw = String(value);

    const color =
      [
        "high",
        "post_eol",
        "confirmed_stockout",
        "invalid_accounting",
      ].includes(raw)
        ? "bg-red-500/10 text-red-300"

        : [
            "decline",
            "medium",
            "approaching_eol",
            "unconfirmed_stockout_signal",
          ].includes(raw)
        ? "bg-amber-500/10 text-amber-300"

        : [
            "verified",
            "growth",
            "stable",
            "sufficient_history",
          ].includes(raw)
        ? "bg-teal-500/10 text-teal-300"

        : "bg-slate-800 text-slate-300";

    return (
      <span
        className={`inline-flex rounded-full px-2.5 py-1 text-xs ${color}`}
      >
        {raw.replaceAll("_", " ")}
      </span>
    );
  }

  if (typeof value === "boolean") {
    return value ? "Yes" : "No";
  }

  if (typeof value === "number") {
    const number =
      column.format === "ratio"
        ? value * 100
        : value;

    const formatted = number.toLocaleString(
      undefined,
      { maximumFractionDigits: 2 },
    );

    return (
      formatted +
      (
        column.format === "ratio" ||
        column.format === "percent"
          ? "%"
          : ""
      )
    );
  }

  if (column.format === "date") {
    return String(value).slice(0, 10);
  }

  return String(value);
}

export default function ProductReportTable({
  title,
  columns,
  data,
  loading,
  error,
  offset,
  limit,
  onPage,
}: Props) {
  const total = data?.total ?? 0;
  const items = data?.items ?? [];

  return (
    <section className="panel overflow-hidden">
      <div className="flex items-center justify-between gap-3 p-5">
        <h2 className="font-semibold">
          {title}
        </h2>

        {loading && (
          <LoaderCircle
            size={17}
            className="animate-spin text-teal-400"
          />
        )}
      </div>

      {error && (
        <p className="px-5 pb-5 text-sm text-amber-300">
          {error}
        </p>
      )}

      <div className="overflow-x-auto">
        <table className="w-full whitespace-nowrap text-left text-sm">
          <thead className="bg-slate-900/60 text-xs text-slate-400">
            <tr>
              {columns.map((column) => (
                <th
                  key={column.key}
                  className="p-3 font-medium"
                >
                  {column.label}
                </th>
              ))}
            </tr>
          </thead>

          <tbody>
            {items.map((item, index) => (
              <tr
                key={`${data?.run_id}-${offset + index}`}
                className="border-t border-slate-800 hover:bg-slate-900/50"
              >
                {columns.map((column) => (
                  <td
                    key={column.key}
                    className="p-3"
                  >
                    {renderValue(
                      item[column.key],
                      column,
                    )}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {!loading && !error && !items.length && (
        <div className="p-10 text-center text-sm text-slate-500">
          No matching report observations
        </div>
      )}

      <div className="flex items-center justify-between gap-3 border-t border-slate-800 p-4">
        <p className="text-xs text-slate-400">
          {total === 0 ? 0 : offset + 1}
          {" – "}
          {Math.min(offset + limit, total)}
          {" of "}
          {total.toLocaleString()}
        </p>

        <div className="flex gap-2">
          <button
            type="button"
            aria-label="Previous page"
            disabled={offset === 0 || loading}
            onClick={() =>
              onPage(
                Math.max(0, offset - limit),
              )
            }
            className="rounded-lg border border-slate-700 p-2 disabled:opacity-30"
          >
            <ChevronLeft size={16} />
          </button>

          <button
            type="button"
            aria-label="Next page"
            disabled={
              offset + limit >= total || loading
            }
            onClick={() =>
              onPage(offset + limit)
            }
            className="rounded-lg border border-slate-700 p-2 disabled:opacity-30"
          >
            <ChevronRight size={16} />
          </button>
        </div>
      </div>
    </section>
  );
}
