
import { useState } from "react";

import {
  Play,
  LoaderCircle,
  AlertTriangle,
  CheckCircle2,
} from "lucide-react";

import {
  useRunExceptionCollection,
} from "../../hooks/useExceptions";

import {
  errorMessage,
  formatNumber,
  shortIdentifier,
} from "../../utils/exceptions";

interface Props {
  serverRunning: boolean;
}

export default function ExceptionCollectionControls({
  serverRunning,
}: Props) {
  const [allowProvisional, setAllowProvisional] =
    useState(false);

  const [planId, setPlanId] = useState("");

  const collection = useRunExceptionCollection();

  const busy =
    collection.isPending || serverRunning;

  const normalizedPlan = planId.trim();

  const validPlan =
    normalizedPlan === "" ||
    /^[a-fA-F0-9]{32}$/.test(normalizedPlan) ||
    /^[a-fA-F0-9]{8}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{4}-[a-fA-F0-9]{12}$/.test(
      normalizedPlan,
    );

  return (
    <section className="rounded-xl border border-slate-800 bg-[#0e1625] p-5">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h2 className="text-sm font-semibold text-white">
            Analytical collection
          </h2>

          <p className="mt-2 text-xs leading-5 text-slate-500">
            Collect compatible analytical evidence and
            publish persistent planner observations.
          </p>
        </div>

        <Play className="h-5 w-5 shrink-0 text-teal-400" />
      </div>

      <div className="mt-5 grid items-end gap-4 lg:grid-cols-[1fr_1fr_auto]">
        <div>
          <label
            htmlFor="procurement-plan-id"
            className="mb-2 block text-xs text-slate-400"
          >
            Procurement plan ID (optional)
          </label>

          <input
            id="procurement-plan-id"
            value={planId}
            onChange={(event) =>
              setPlanId(event.target.value)
            }
            disabled={busy}
            maxLength={36}
            placeholder="Enter baseline or scenario plan UUID"
            className="
              w-full rounded-lg
              border border-slate-700
              bg-[#080e19] px-3 py-2.5
              text-sm text-slate-200
              outline-none
              focus:border-teal-500
              disabled:opacity-50
            "
          />

          {!validPlan && (
            <p className="mt-2 text-xs text-red-300">
              Enter a valid procurement plan identifier.
            </p>
          )}
        </div>

        <label className="flex min-h-11 items-center gap-3 rounded-lg border border-slate-800 bg-[#080e19] p-3">
          <input
            type="checkbox"
            checked={allowProvisional}
            disabled={busy}
            onChange={(event) =>
              setAllowProvisional(
                event.target.checked,
              )
            }
            className="accent-teal-500"
          />

          <span className="text-xs text-slate-300">
            Authorize provisional analytical sources
          </span>
        </label>

        <button
          type="button"
          disabled={busy || !validPlan}
          onClick={() =>
            collection.mutate({
              allow_provisional: allowProvisional,
              procurement_plan_id:
                normalizedPlan || null,
            })
          }
          className="
            flex items-center justify-center gap-2
            rounded-lg bg-teal-500 px-5 py-3
            text-sm font-semibold text-slate-950
            transition hover:bg-teal-400
            disabled:cursor-not-allowed
            disabled:opacity-40
          "
        >
          {busy ? (
            <LoaderCircle className="h-4 w-4 animate-spin" />
          ) : (
            <Play className="h-4 w-4" />
          )}

          {busy ? "Collecting" : "Collect evidence"}
        </button>
      </div>

      {!normalizedPlan && (
        <p className="mt-3 text-xs text-slate-500">
          Procurement will not be collected unless
          an existing compatible plan is selected.
        </p>
      )}

      {collection.error && (
        <div
          role="alert"
          className="mt-5 flex items-start gap-3 rounded-lg border border-amber-500/20 bg-amber-500/5 p-4"
        >
          <AlertTriangle className="h-4 w-4 shrink-0 text-amber-400" />

          <div>
            <p className="text-sm text-amber-300">
              Collection could not be completed
            </p>

            <p className="mt-2 text-xs leading-5 text-slate-400">
              {errorMessage(collection.error)}
            </p>
          </div>
        </div>
      )}

      {collection.isSuccess && collection.data && (
        <div
          role="status"
          className="mt-5 rounded-lg border border-teal-500/20 bg-teal-500/5 p-4"
        >
          <div className="flex items-center gap-2">
            <CheckCircle2 className="h-4 w-4 text-teal-400" />

            <p className="text-sm text-teal-300">
              {collection.data.idempotent
                ? "Existing publication reused"
                : "Collection published successfully"}
            </p>
          </div>

          <div className="mt-4 grid gap-3 sm:grid-cols-3">
            {[
              {
                label: "New cases",
                value: collection.data.created_cases,
              },
              {
                label: "Repeated observations",
                value: collection.data.observed_cases,
              },
              {
                label: "Recurrence alerts",
                value: collection.data.recurrences_detected,
              },
            ].map((item) => (
              <div key={item.label}>
                <p className="text-xs text-slate-500">
                  {item.label}
                </p>

                <p className="mt-1 text-lg text-white">
                  {formatNumber(item.value, 0)}
                </p>
              </div>
            ))}
          </div>

          <p className="mt-3 font-mono text-xs text-slate-500">
            Publication: {shortIdentifier(
              collection.data.run_id,
            )}
          </p>
        </div>
      )}
    </section>
  );
}
