
import { useState } from "react";

import {
  ListFilter,
  Search,
  ChevronLeft,
  ChevronRight,
  LoaderCircle,
  Inbox,
  AlertTriangle,
} from "lucide-react";

import type {
  ExceptionFilters,
  ExceptionPriority,
  ExceptionSource,
  ExceptionStatus,
} from "../../types/exceptions";

import {
  useExceptionCases,
} from "../../hooks/useExceptions";

import {
  SOURCE_LABELS,
  STATUS_LABELS,
  STATUS_STYLES,
  PRIORITY_LABELS,
  PRIORITY_STYLES,
  errorMessage,
  formatNumber,
  humanize,
  formatTimestamp,
} from "../../utils/exceptions";

interface Props {
  selectedId: string | null;
  latestPublicationId: string | null;
  onSelect: (id: string) => void;
}

const PAGE_SIZE = 20;

const selectClass = `
  min-w-0 rounded-lg
  border border-slate-700
  bg-[#080e19] px-3 py-2.5
  text-xs text-slate-300
  outline-none focus:border-teal-500
`;

export default function ExceptionQueue({
  selectedId,
  latestPublicationId,
  onSelect,
}: Props) {
  const [filters, setFilters] =
    useState<ExceptionFilters>({
      limit: PAGE_SIZE,
      offset: 0,
    });

  const [skuInput, setSkuInput] = useState("");

  const [regionInput, setRegionInput] =
    useState("");

  const cases = useExceptionCases(filters);

  const total = cases.data?.total ?? 0;

  const offset = filters.offset ?? 0;

  function updateFilters(
    changes: Partial<ExceptionFilters>,
  ) {
    setFilters((previous) => ({
      ...previous,
      ...changes,
      offset: 0,
    }));
  }

  function reset() {
    setSkuInput("");
    setRegionInput("");

    setFilters({
      limit: PAGE_SIZE,
      offset: 0,
    });
  }

  return (
    <section className="min-w-0 rounded-xl border border-slate-800 bg-[#0e1625] p-5">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <ListFilter className="h-5 w-5 text-teal-400" />

          <h2 className="text-sm font-semibold text-white">
            Exception queue
          </h2>
        </div>

        <span className="text-xs text-slate-400">
          {cases.data
            ? `${formatNumber(total, 0)} cases`
            : "—"}
        </span>
      </div>

      <div className="mt-5 grid gap-3 sm:grid-cols-3">
        <select
          aria-label="Filter by priority"
          value={filters.priority ?? ""}
          onChange={(event) =>
            updateFilters({
              priority:
                (event.target.value as ExceptionPriority) ||
                undefined,
            })
          }
          className={selectClass}
        >
          <option value="">All priorities</option>

          {Object.entries(PRIORITY_LABELS).map(
            ([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ),
          )}
        </select>

        <select
          aria-label="Filter by source"
          value={filters.source ?? ""}
          onChange={(event) =>
            updateFilters({
              source:
                (event.target.value as ExceptionSource) ||
                undefined,
            })
          }
          className={selectClass}
        >
          <option value="">All sources</option>

          {Object.entries(SOURCE_LABELS).map(
            ([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ),
          )}
        </select>

        <select
          aria-label="Filter by status"
          value={filters.status ?? ""}
          onChange={(event) =>
            updateFilters({
              status:
                (event.target.value as ExceptionStatus) ||
                undefined,
            })
          }
          className={selectClass}
        >
          <option value="">All statuses</option>

          {Object.entries(STATUS_LABELS).map(
            ([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ),
          )}
        </select>
      </div>

      <form
        onSubmit={(event) => {
          event.preventDefault();

          updateFilters({
            sku: skuInput.trim() || undefined,
            region: regionInput.trim() || undefined,
          });
        }}
        className="mt-3 grid gap-3 sm:grid-cols-[1fr_1fr_auto_auto]"
      >
        <input
          aria-label="Exact SKU filter"
          placeholder="Exact SKU"
          value={skuInput}
          maxLength={256}
          onChange={(event) =>
            setSkuInput(event.target.value)
          }
          className={selectClass}
        />

        <input
          aria-label="Exact region filter"
          placeholder="Exact region"
          value={regionInput}
          maxLength={256}
          onChange={(event) =>
            setRegionInput(event.target.value)
          }
          className={selectClass}
        />

        <button
          type="submit"
          className="flex items-center justify-center gap-2 rounded-lg bg-teal-500/10 px-4 py-2 text-xs text-teal-300 hover:bg-teal-500/20"
        >
          <Search className="h-3.5 w-3.5" />

          Filter
        </button>

        <button
          type="button"
          onClick={reset}
          className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-400 hover:bg-slate-800"
        >
          Reset
        </button>
      </form>

      {cases.isPending && (
        <div className="flex min-h-48 items-center justify-center gap-3 text-sm text-slate-500">
          <LoaderCircle className="h-5 w-5 animate-spin text-teal-400" />

          Loading cases
        </div>
      )}

      {cases.error && (
        <div
          role="alert"
          className="mt-5 flex items-start gap-3 rounded-lg border border-red-500/20 p-4 text-xs text-red-300"
        >
          <AlertTriangle className="h-4 w-4 shrink-0" />

          {errorMessage(cases.error)}
        </div>
      )}

      {!cases.error &&
        cases.data &&
        cases.data.items.length === 0 && (
          <div className="flex min-h-64 flex-col items-center justify-center px-5 text-center">
            <Inbox className="h-9 w-9 text-slate-600" />

            <h3 className="mt-4 text-sm font-medium text-slate-300">
              {latestPublicationId
                ? "No matching cases"
                : "Awaiting analytical publication"}
            </h3>

            <p className="mt-2 max-w-sm text-xs leading-5 text-slate-500">
              {latestPublicationId
                ? "Adjust the queue filters to inspect other cases."
                : "No compatible analytical collection has been published to the planner workspace."}
            </p>
          </div>
        )}

      {!cases.error &&
        cases.data &&
        cases.data.items.length > 0 && (
          <>
            <div className="mt-5 max-h-[620px] space-y-2 overflow-y-auto pr-1">
              {cases.data.items.map((item) => {
                const latest =
                  item.latest_run_id ===
                  latestPublicationId;

                return (
                  <button
                    key={item.exception_id}
                    type="button"
                    onClick={() =>
                      onSelect(item.exception_id)
                    }
                    aria-pressed={
                      selectedId === item.exception_id
                    }
                    className={`
                      w-full rounded-lg border
                      p-4 text-left transition
                      ${
                        selectedId === item.exception_id
                          ? "border-teal-500/60 bg-teal-500/5"
                          : "border-slate-800 bg-[#080e19] hover:border-slate-600"
                      }
                    `}
                  >
                    <div className="flex items-center justify-between gap-3">
                      <span className="text-xs text-slate-400">
                        {SOURCE_LABELS[item.source]}
                      </span>

                      <span
                        className={`rounded-md border px-2 py-1 text-[10px] font-medium ${PRIORITY_STYLES[item.priority]}`}
                      >
                        {PRIORITY_LABELS[item.priority]}
                      </span>
                    </div>

                    <h3 className="mt-3 break-words text-sm font-medium text-slate-100">
                      {humanize(item.signal)}
                    </h3>

                    <p className="mt-2 break-words text-xs text-slate-400">
                      {item.sku ?? "Unspecified SKU"}
                      {" · "}
                      {item.region ?? "Unspecified region"}
                    </p>

                    <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
                      <span
                        className={`text-xs ${STATUS_STYLES[item.status]}`}
                      >
                        {STATUS_LABELS[item.status]}
                      </span>

                      <span className="text-[10px] text-slate-500">
                        {latest
                          ? "Latest publication"
                          : "Historical only"}
                      </span>
                    </div>

                    <div className="mt-3 border-t border-slate-800 pt-2 text-[10px] text-slate-500">
                      Last observed:{" "}
                      {formatTimestamp(item.last_seen_at)}
                    </div>

                    {Boolean(item.recurrence_pending) && (
                      <p className="mt-2 text-xs text-amber-300">
                        Recurrence review required
                      </p>
                    )}
                  </button>
                );
              })}
            </div>

            <div className="mt-5 flex items-center justify-between border-t border-slate-800 pt-4">
              <span className="text-xs text-slate-500">
                {offset + 1}–{Math.min(
                  offset + cases.data.items.length,
                  total,
                )} of {formatNumber(total, 0)}
              </span>

              <div className="flex gap-2">
                <button
                  type="button"
                  aria-label="Previous page"
                  disabled={
                    offset === 0 || cases.isFetching
                  }
                  onClick={() =>
                    setFilters((previous) => ({
                      ...previous,
                      offset: Math.max(
                        0,
                        offset - PAGE_SIZE,
                      ),
                    }))
                  }
                  className="rounded-lg border border-slate-700 p-2 text-slate-400 hover:bg-slate-800 disabled:opacity-30"
                >
                  <ChevronLeft className="h-4 w-4" />
                </button>

                <button
                  type="button"
                  aria-label="Next page"
                  disabled={
                    offset + PAGE_SIZE >= total ||
                    cases.isFetching
                  }
                  onClick={() =>
                    setFilters((previous) => ({
                      ...previous,
                      offset: offset + PAGE_SIZE,
                    }))
                  }
                  className="rounded-lg border border-slate-700 p-2 text-slate-400 hover:bg-slate-800 disabled:opacity-30"
                >
                  <ChevronRight className="h-4 w-4" />
                </button>
              </div>
            </div>
          </>
        )}
    </section>
  );
}
