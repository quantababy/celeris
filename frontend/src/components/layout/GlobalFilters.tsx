
import { Filter, RotateCcw } from "lucide-react";
import { useFilterStore } from "../../store/filterStore";

const dimensions = [
  "Family",
  "SKU",
  "Region",
  "Channel",
  "Customer",
];

export default function GlobalFilters() {
  const { filters, setFilter, resetFilters } =
    useFilterStore();

  const invalidRange =
    filters.startDate &&
    filters.endDate &&
    filters.startDate > filters.endDate;

  return (
    <section className="panel p-4">
      <div className="mb-4 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Filter size={16} className="text-teal-400" />

          <span className="text-sm font-medium">
            Global filters
          </span>
        </div>

        <button
          onClick={resetFilters}
          className="flex items-center gap-2 text-xs text-slate-400 transition-colors hover:text-teal-400"
        >
          <RotateCcw size={13} />
          Reset
        </button>
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 xl:grid-cols-7">
        {dimensions.map((dimension) => (
          <label key={dimension} className="block">
            <span className="mb-1.5 block text-xs text-slate-500">
              {dimension}
            </span>

            <select
              disabled
              className="filter-input cursor-not-allowed opacity-60"
              title="Available after dataset validation"
            >
              <option>All {dimension}</option>
            </select>
          </label>
        ))}

        <label>
          <span className="mb-1.5 block text-xs text-slate-500">
            Start date
          </span>

          <input
            type="date"
            value={filters.startDate}
            max={filters.endDate || undefined}
            onChange={(event) =>
              setFilter("startDate", event.target.value)
            }
            className="filter-input"
          />
        </label>

        <label>
          <span className="mb-1.5 block text-xs text-slate-500">
            End date
          </span>

          <input
            type="date"
            value={filters.endDate}
            min={filters.startDate || undefined}
            onChange={(event) =>
              setFilter("endDate", event.target.value)
            }
            className="filter-input"
          />
        </label>
      </div>

      {invalidRange && (
        <p className="mt-3 text-xs text-red-400">
          Start date must be before or equal to end date.
        </p>
      )}

      <p className="mt-3 text-[11px] text-slate-500">
        Dimension filters will become available after the
        datasets are validated. Date selections are stored
        globally and will be applied when analytical APIs
        are implemented.
      </p>
    </section>
  );
}
