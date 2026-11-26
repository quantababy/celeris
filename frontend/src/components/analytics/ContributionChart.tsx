
import type {
  Contribution,
} from "../../types/analytics";

interface Props {
  title: string;
  data: Contribution[];
}

export default function ContributionChart({
  title,
  data,
}: Props) {
  return (
    <div className="panel space-y-5 p-5">
      <div>
        <h2 className="font-semibold text-slate-100">
          {title}
        </h2>

        <p className="mt-1 text-xs text-slate-400">
          Share of known unconstrained demand
        </p>
      </div>

      {!data.length && (
        <p className="py-8 text-center text-sm text-slate-500">
          No contribution data available.
        </p>
      )}

      {data.map((row) => {
        const share =
          row.known_demand_share_pct;

        const coverage = row.coverage;

        return (
          <div
            key={row.name}
            className="space-y-2"
          >
            <div className="flex items-center justify-between gap-3">
              <span className="truncate text-sm text-slate-300">
                {row.name}
              </span>

              <span className="text-sm font-medium">
                {share === null
                  ? "—"
                  : `${share.toFixed(1)}%`}
              </span>
            </div>

            <div className="h-2 overflow-hidden rounded-full bg-slate-800">
              <div
                className="h-full rounded-full bg-teal-400 transition-all duration-500"
                style={{
                  width: `${Math.min(
                    100,
                    Math.max(0, share ?? 0),
                  )}%`,
                }}
              />
            </div>

            <div className="flex justify-between text-xs text-slate-500">
              <span>
                {row.known_units?.toLocaleString(
                  undefined,
                  {
                    maximumFractionDigits: 1,
                  },
                ) ?? "—"} units
              </span>

              <span
                className={
                  coverage !== null &&
                  coverage < 1
                    ? "text-amber-300"
                    : "text-slate-500"
                }
              >
                Coverage:{" "}
                {coverage === null
                  ? "—"
                  : `${(
                      coverage * 100
                    ).toFixed(1)}%`}
              </span>
            </div>
          </div>
        );
      })}
    </div>
  );
}
