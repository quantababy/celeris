
import { useState } from "react";

import {
  AlertTriangle,
  CheckCircle2,
  LoaderCircle,
  ShieldCheck,
} from "lucide-react";

import type {
  ExceptionCase,
  ExceptionStatus,
} from "../../types/exceptions";

import {
  useTransitionException,
  useAssignException,
  useAddExceptionNote,
} from "../../hooks/useExceptions";

import {
  ALLOWED_TRANSITIONS,
  STATUS_LABELS,
  STATUS_STYLES,
  requiresTransitionNote,
  errorMessage,
} from "../../utils/exceptions";

type ActionMode = "transition" | "assign" | "note";

interface Props {
  record: ExceptionCase;
  refreshing?: boolean;
}

const inputClass = `
  w-full rounded-lg border border-slate-700
  bg-[#080e19] px-3 py-2.5
  text-sm text-slate-200 outline-none
  focus:border-teal-500 disabled:opacity-50
`;

export default function ExceptionWorkflowActions({
  record,
  refreshing = false,
}: Props) {
  const transition = useTransitionException();
  const assignment = useAssignException();
  const noteMutation = useAddExceptionNote();

  const [mode, setMode] =
    useState<ActionMode>("transition");

  const [expectedVersion, setExpectedVersion] =
    useState(record.version);

  const [target, setTarget] =
    useState<ExceptionStatus | "">("");

  const [owner, setOwner] =
    useState(record.owner ?? "");

  const [note, setNote] = useState("");

  const [message, setMessage] =
    useState<string | null>(null);

  const [failure, setFailure] =
    useState<string | null>(null);

  const [submitting, setSubmitting] =
    useState(false);

  const busy =
    submitting ||
    transition.isPending ||
    assignment.isPending ||
    noteMutation.isPending;

  const stale =
    expectedVersion !== record.version;

  const allowed =
    ALLOWED_TRANSITIONS[record.status];

  const normalizedNote = note.trim();

  const noteRequired =
    mode === "note" ||
    (
      mode === "transition" &&
      target !== "" &&
      requiresTransitionNote(
        record.status,
        target,
      )
    );

  const validTransition =
    target !== "" && allowed.includes(target);

  const valid =
    !stale &&
    !busy &&
    !refreshing &&
    normalizedNote.length <= 4000 &&
    (
      !noteRequired ||
      normalizedNote.length > 0
    ) &&
    (
      mode !== "transition" ||
      validTransition
    ) &&
    (
      mode !== "assign" ||
      (
        owner.trim().length <= 128 &&
        (owner.trim() || null) !== record.owner
      )
    );

  function resetDraft(
    current: ExceptionCase = record,
  ) {
    setExpectedVersion(current.version);
    setTarget("");
    setOwner(current.owner ?? "");
    setNote("");
    setFailure(null);
    setMessage(null);

    transition.reset();
    assignment.reset();
    noteMutation.reset();
  }

  async function submit() {
    if (!valid) return;

    setSubmitting(true);
    setMessage(null);
    setFailure(null);

    try {
      let updated: ExceptionCase;

      if (mode === "transition" && target) {
        updated = await transition.mutateAsync({
          id: record.exception_id,

          request: {
            target_status: target,
            expected_version: expectedVersion,
            note: normalizedNote || null,
          },
        });
      } else if (mode === "assign") {
        updated = await assignment.mutateAsync({
          id: record.exception_id,

          request: {
            owner: owner.trim() || null,
            expected_version: expectedVersion,
          },
        });
      } else if (mode === "note") {
        updated = await noteMutation.mutateAsync({
          id: record.exception_id,

          request: {
            text: normalizedNote,
            expected_version: expectedVersion,
          },
        });
      } else {
        return;
      }

      resetDraft(updated);

      setMessage(
        `Planner action recorded. Case version ${updated.version}.`,
      );
    } catch (error) {
      setFailure(errorMessage(error));
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="rounded-xl border border-slate-800 bg-[#0e1625] p-5">
      <div className="flex items-center gap-3">
        <ShieldCheck className="h-5 w-5 text-teal-400" />

        <h3 className="text-sm font-semibold text-white">
          Planner workflow
        </h3>
      </div>

      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 rounded-lg bg-[#080e19] p-4">
        <div>
          <p className="text-xs text-slate-500">
            Current status
          </p>

          <p className={`mt-1 text-sm font-medium ${
            STATUS_STYLES[record.status]
          }`}>
            {STATUS_LABELS[record.status]}
          </p>
        </div>

        <div className="text-right">
          <p className="text-xs text-slate-500">
            Current version
          </p>

          <p className="mt-1 font-mono text-sm text-white">
            {record.version}
          </p>
        </div>
      </div>

      {Boolean(record.recurrence_pending) && (
        <div className="mt-4 rounded-lg border border-amber-500/20 bg-amber-500/5 p-3 text-xs leading-5 text-amber-300">
          Changed analytical evidence has been detected
          after resolution. Review the latest observation
          before deciding whether to reopen this case.
        </div>
      )}

      <div className="mt-5 grid grid-cols-3 gap-2">
        {([
          ["transition", "Change status"],
          ["assign", "Assign owner"],
          ["note", "Add note"],
        ] as const).map(([value, label]) => (
          <button
            key={value}
            type="button"
            disabled={busy}
            aria-pressed={mode === value}
            onClick={() => {
              setMode(value);
              resetDraft();
            }}
            className={`rounded-lg border px-2 py-2.5 text-xs transition disabled:opacity-50 ${
              mode === value
                ? "border-teal-500/40 bg-teal-500/10 text-teal-300"
                : "border-slate-800 text-slate-400 hover:bg-slate-800"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {stale && (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-amber-500/30 bg-amber-500/5 p-4"
        >
          <p className="text-xs leading-5 text-amber-300">
            Your draft uses version {expectedVersion},
            but the case is now version {record.version}.
            Review the updated evidence before continuing.
          </p>

          <button
            type="button"
            disabled={busy || refreshing}
            onClick={() => resetDraft()}
            className="mt-3 rounded-lg border border-amber-500/30 px-3 py-2 text-xs text-amber-300"
          >
            Discard draft and use current version
          </button>
        </div>
      )}

      <form
        className="mt-5 space-y-4"
        onSubmit={(event) => {
          event.preventDefault();
          void submit();
        }}
      >
        {mode === "transition" && (
          <div>
            <label
              htmlFor="exception-target-status"
              className="mb-2 block text-xs text-slate-400"
            >
              Permitted next status
            </label>

            <select
              id="exception-target-status"
              value={target}
              disabled={busy || stale}
              onChange={(event) =>
                setTarget(
                  event.target.value as
                    ExceptionStatus | "",
                )
              }
              className={inputClass}
            >
              <option value="">
                Select next status
              </option>

              {allowed.map((status) => (
                <option key={status} value={status}>
                  {STATUS_LABELS[status]}
                </option>
              ))}
            </select>
          </div>
        )}

        {mode === "assign" && (
          <div>
            <label
              htmlFor="exception-owner"
              className="mb-2 block text-xs text-slate-400"
            >
              Assigned planner
            </label>

            <input
              id="exception-owner"
              value={owner}
              disabled={busy || stale}
              maxLength={128}
              placeholder="Planner identifier"
              onChange={(event) =>
                setOwner(event.target.value)
              }
              className={inputClass}
            />

            <p className="mt-2 text-xs text-slate-500">
              Leave empty to remove the current assignment.
            </p>
          </div>
        )}

        {mode !== "assign" && (
          <div>
            <label
              htmlFor="exception-workflow-note"
              className="mb-2 block text-xs text-slate-400"
            >
              {mode === "note"
                ? "Investigation note"
                : "Decision explanation"}

              {noteRequired ? " (required)" : " (optional)"}
            </label>

            <textarea
              id="exception-workflow-note"
              rows={4}
              value={note}
              disabled={busy || stale}
              maxLength={4000}
              required={noteRequired}
              onChange={(event) =>
                setNote(event.target.value)
              }
              placeholder="Document reviewed evidence and reasoning..."
              className={inputClass}
            />

            <p className="mt-1 text-right text-[10px] text-slate-500">
              {note.length}/4000
            </p>
          </div>
        )}

        {failure && (
          <div
            role="alert"
            className="flex items-start gap-3 rounded-lg border border-red-500/20 bg-red-500/5 p-3 text-xs text-red-300"
          >
            <AlertTriangle className="h-4 w-4 shrink-0" />

            {failure}
          </div>
        )}

        {message && (
          <div
            role="status"
            className="flex items-start gap-3 rounded-lg border border-teal-500/20 bg-teal-500/5 p-3 text-xs text-teal-300"
          >
            <CheckCircle2 className="h-4 w-4 shrink-0" />

            {message}
          </div>
        )}

        <button
          type="submit"
          disabled={!valid}
          className="flex w-full items-center justify-center gap-2 rounded-lg bg-teal-500 px-4 py-3 text-sm font-semibold text-slate-950 transition hover:bg-teal-400 disabled:cursor-not-allowed disabled:opacity-40"
        >
          {busy && (
            <LoaderCircle className="h-4 w-4 animate-spin" />
          )}

          {busy
            ? "Recording action"
            : mode === "transition"
              ? "Apply status transition"
              : mode === "assign"
                ? "Update assignment"
                : "Save investigation note"}
        </button>
      </form>

      <p className="mt-4 text-xs leading-5 text-slate-500">
        Planner decisions are audited. Resolving an
        exception does not modify forecasts, purchase
        orders or original analytical evidence.
      </p>
    </section>
  );
}
