
import type {
  ReportRow,
  ReportValue,
} from "../../types/productIntelligence";

interface Props {
  rows: ReportRow[];
}

function number(
  value: ReportValue | undefined,
): number | null {
  if (
    value === null ||
    value === undefined ||
    typeof value === "boolean" ||
    value === ""
  ) {
    return null;
  }

  const result = Number(value);

  return Number.isFinite(result)
    ? result
    : null;
}

function format(value: number | null) {
  return value === null
    ? "—"
    : value.toLocaleString(undefined, {
        maximumFractionDigits: 2,
      });
}

export default function ProductTransitionChart({
  rows,
}: Props) {
  const visible = rows.slice(0, 12);

  return (
    <section className="panel space-y-4 p-5">
      <div>
        <h2 className="font-semibold">
          Product transition comparison
        </h2>

        <p className="mt-1 text-xs text-slate-400">
          Comparable predecessor and successor
          demand within each region.
        </p>
      </div>

      {!visible.length && (
        <p className="py-8 text-center text-sm text-slate-500">
          No transition evidence available.
        </p>
      )}

      <div className="grid gap-4 xl:grid-cols-2">
        {visible.map((row, index) => {
          const previous = number(
            row.predecessor_demand,
          );

          const successor = number(
            row.successor_demand,
          );

          const share = number(
            row.successor_share_pct,
          );

          const verified =
            row.relationship_verified === true ||
            String(
              row.relationship_verified,
            ).toLowerCase() === "true";

          return (
            <article
              key={[
                row.Predecessor_SKU,
                row.Successor_SKU,
                row.Region,
                index,
              ].join(":")}
              className="space-y-4 rounded-xl border border-slate-800 bg-slate-900/40 p-4"
            >
              <div className="flex items-center justify-between gap-2">
                <p className="text-xs text-slate-400">
                  {String(row.Region)}
                </p>

                <span
                  className={
                    verified
                      ? "text-xs text-teal-400"
                      : "text-xs text-amber-300"
                  }
                >
                  {verified
                    ? "Verified relationship"
                    : "Unverified relationship"}
                </span>
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <p className="text-xs text-slate-400">
                    Predecessor
                  </p>

                  <p className="mt-1 break-all text-sm font-medium">
                    {String(row.Predecessor_SKU)}
                  </p>

                  <p className="mt-2 text-xl font-semibold">
                    {format(previous)}
                  </p>
                </div>

                <div>
                  <p className="text-xs text-slate-400">
                    Successor
                  </p>

                  <p className="mt-1 break-all text-sm font-medium">
                    {String(row.Successor_SKU)}
                  </p>

                  <p className="mt-2 text-xl font-semibold text-teal-400">
                    {format(successor)}
                  </p>
                </div>
              </div>

              {share !== null &&
                share >= 0 &&
                share <= 100 ? (
                <>
                  <div className="flex h-5 overflow-hidden rounded-md bg-slate-800">
                    <div
                      className="bg-slate-500 transition-all duration-500"
                      style={{
                        width: `${100 - share}%`,
                      }}
                    />

                    <div
                      className="bg-teal-500 transition-all duration-500"
                      style={{
                        width: `${share}%`,
                      }}
                    />
                  </div>

                  <p className="text-xs text-slate-400">
                    Successor share: {format(share)}%
                  </p>
                </>
              ) : (
                <div className="rounded-lg bg-slate-800 p-3 text-xs text-slate-400">
                  Comparable demand share unavailable
                </div>
              )}

              <div className="flex justify-between text-xs text-slate-400">
                <span>Comparable months</span>

                <span>
                  {format(
                    number(row.comparable_months),
                  )}
                </span>
              </div>
            </article>
          );
        })}
      </div>

      <p className="text-xs text-slate-500">
        Showing up to 12 relationships from the
        current report page. Demand share does
        not establish causal product migration.
      </p>
    </section>
  );
}
