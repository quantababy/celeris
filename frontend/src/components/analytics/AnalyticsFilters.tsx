
import { RotateCcw } from "lucide-react";

import type {
  AnalyticsFilters as FilterValues,
  AnalyticsDimensions,
} from "../../types/analytics";

interface Props {
  value: FilterValues;
  dimensions?: AnalyticsDimensions;
  onChange: (value: FilterValues) => void;
}

export default function AnalyticsFilters({
  value,
  dimensions,
  onChange,
}: Props) {
  function update(
    key: keyof FilterValues,
    next: string,
  ) {
    onChange({
      ...value,
      [key]: next || undefined,

      ...(key === "family"
        ? { sku: undefined }
        : {}),
    });
  }

  return (
    <div className="panel space-y-4 p-4">
      <div className="flex items-center justify-between">
        <h2 className="text-sm font-semibold">
          Analysis filters
        </h2>

        <button
          onClick={() => onChange({})}
          className="flex items-center gap-2 text-xs text-slate-400 hover:text-teal-400"
        >
          <RotateCcw size={13} />
          Reset
        </button>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
        {[
          {
            key: "family" as const,
            title: "Product family",
            options: dimensions?.Product_Family,
          },
          {
            key: "sku" as const,
            title: "SKU",
            options: dimensions?.SKU_ID,
          },
          {
            key: "region" as const,
            title: "Region",
            options: dimensions?.Region,
          },
        ].map((item) => (
          <label
            key={item.key}
            className="space-y-2"
          >
            <span className="text-xs text-slate-400">
              {item.title}
            </span>

            <select
              value={value[item.key] ?? ""}
              onChange={(event) =>
                update(
                  item.key,
                  event.target.value,
                )
              }
              className="filter-input w-full"
            >
              <option value="">All</option>

              {item.options?.map((option) => (
                <option
                  key={option}
                  value={option}
                >
                  {option}
                </option>
              ))}
            </select>
          </label>
        ))}

        <label className="space-y-2">
          <span className="text-xs text-slate-400">
            Historical start
          </span>

          <input
            type="date"
            value={value.start ?? ""}
            min={dimensions?.start?.slice(0, 10)}
            max={value.end ?? dimensions?.end?.slice(0, 10)}
            onChange={(event) =>
              update("start", event.target.value)
            }
            className="filter-input w-full"
          />
        </label>

        <label className="space-y-2">
          <span className="text-xs text-slate-400">
            Historical end
          </span>

          <input
            type="date"
            value={value.end ?? ""}
            min={value.start ?? dimensions?.start?.slice(0, 10)}
            max={dimensions?.end?.slice(0, 10)}
            onChange={(event) =>
              update("end", event.target.value)
            }
            className="filter-input w-full"
          />
        </label>
      </div>
    </div>
  );
}
