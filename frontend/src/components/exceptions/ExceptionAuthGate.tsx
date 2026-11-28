
import {
  useEffect,
  useRef,
  useState,
} from "react";

import type {
  FormEvent,
  ReactNode,
} from "react";

import {
  ShieldCheck,
  ShieldAlert,
  KeyRound,
  LoaderCircle,
  LogOut,
  LockKeyhole,
} from "lucide-react";

import {
  useQueryClient,
} from "@tanstack/react-query";

import {
  useExceptionAuthStore,
} from "../../store/exceptionAuthStore";

import {
  exceptionService,
} from "../../services/exception.service";

import {
  exceptionKeys,
} from "../../hooks/useExceptions";

import {
  errorMessage,
} from "../../utils/exceptions";

interface Props {
  children: ReactNode;
}

export default function ExceptionAuthGate({
  children,
}: Props) {
  const queryClient = useQueryClient();

  const session = useExceptionAuthStore(
    (state) => state.session,
  );

  const epoch = useExceptionAuthStore(
    (state) => state.sessionEpoch,
  );

  const unlock = useExceptionAuthStore(
    (state) => state.unlock,
  );

  const lock = useExceptionAuthStore(
    (state) => state.lock,
  );

  const [token, setToken] = useState("");

  const [pending, setPending] =
    useState(false);

  const [error, setError] =
    useState<string | null>(null);

  const controllerRef =
    useRef<AbortController | null>(null);

  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;

    return () => {
      mounted.current = false;

      controllerRef.current?.abort();
    };
  }, []);

  useEffect(() => {
    if (!session) {
      void queryClient.cancelQueries({
        queryKey: exceptionKeys.all,
      });

      queryClient.removeQueries({
        queryKey: exceptionKeys.all,
      });
    }
  }, [session, epoch, queryClient]);

  async function authenticate(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();

    if (pending) return;

    const supplied = token.trim();

    if (supplied.length < 32) {
      setError(
        "Enter a valid planner access token.",
      );

      return;
    }

    controllerRef.current?.abort();

    const controller = new AbortController();

    controllerRef.current = controller;

    setPending(true);

    setError(null);

    try {
      const identity =
        await exceptionService.authenticate(
          supplied,
          controller.signal,
        );

      if (
        !mounted.current ||
        controller.signal.aborted
      ) {
        return;
      }

      await queryClient.cancelQueries({
        queryKey: exceptionKeys.all,
      });

      queryClient.removeQueries({
        queryKey: exceptionKeys.all,
      });

      if (
        !mounted.current ||
        controller.signal.aborted
      ) {
        return;
      }

      unlock(supplied, identity);

      setToken("");
    } catch (failure) {
      if (
        mounted.current &&
        !controller.signal.aborted
      ) {
        setError(errorMessage(failure));
      }
    } finally {
      if (mounted.current) {
        setPending(false);
      }
    }
  }

  function logout() {
    lock();

    setToken("");

    setError(null);

    void queryClient.cancelQueries({
      queryKey: exceptionKeys.all,
    });

    queryClient.removeQueries({
      queryKey: exceptionKeys.all,
    });
  }

  if (session) {
    return (
      <div className="space-y-5">
        <div
          className="
            flex flex-wrap items-center
            justify-between gap-4
            rounded-xl border border-slate-800
            bg-[#0e1625] px-4 py-3
          "
        >
          <div className="flex items-center gap-3">
            <ShieldCheck
              className="h-5 w-5 text-teal-400"
            />

            <div>
              <p className="text-sm font-medium text-slate-100">
                {session.actor}
              </p>

              <p className="text-xs text-slate-500">
                Authenticated local planner
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={logout}
            className="
              flex items-center gap-2
              rounded-lg border border-slate-700
              px-3 py-2 text-xs text-slate-300
              transition hover:bg-slate-800
            "
          >
            <LogOut className="h-4 w-4" />

            Lock workspace
          </button>
        </div>

        <div key={epoch}>
          {children}
        </div>
      </div>
    );
  }

  return (
    <section
      className="
        flex min-h-[65vh]
        items-center justify-center
        px-4 py-10
      "
    >
      <div
        className="
          w-full max-w-md
          rounded-2xl border border-slate-800
          bg-[#0e1625] p-8
          shadow-2xl shadow-black/20
        "
      >
        <div
          className="
            mb-6 flex h-14 w-14
            items-center justify-center
            rounded-2xl border border-teal-500/20
            bg-teal-500/10
          "
        >
          <LockKeyhole
            className="h-7 w-7 text-teal-400"
          />
        </div>

        <p
          className="
            text-[10px] font-semibold
            uppercase tracking-[0.25em]
            text-teal-400
          "
        >
          Celeris / Secure operations
        </p>

        <h1 className="mt-3 text-2xl font-semibold text-white">
          Planner workspace
        </h1>

        <p className="mt-3 text-sm leading-6 text-slate-400">
          Unlock exception intelligence, operational
          evidence and the persistent planner workflow.
        </p>

        <form
          onSubmit={authenticate}
          className="mt-7 space-y-4"
        >
          <div>
            <label
              htmlFor="exception-token"
              className="mb-2 block text-xs font-medium text-slate-300"
            >
              Planner access token
            </label>

            <div className="relative">
              <KeyRound
                className="
                  absolute left-3 top-1/2
                  h-4 w-4 -translate-y-1/2
                  text-slate-500
                "
              />

              <input
                id="exception-token"
                type="password"
                value={token}
                onChange={(event) =>
                  setToken(event.target.value)
                }
                disabled={pending}
                autoComplete="off"
                spellCheck={false}
                maxLength={4096}
                required
                placeholder="Enter your access token"
                className="
                  w-full rounded-lg
                  border border-slate-700
                  bg-[#080e19] py-3 pl-10 pr-4
                  text-sm text-white outline-none
                  transition
                  placeholder:text-slate-600
                  focus:border-teal-500/60
                  disabled:opacity-50
                "
              />
            </div>
          </div>

          {error && (
            <div
              role="alert"
              className="
                flex items-start gap-3
                rounded-lg border border-red-500/20
                bg-red-500/5 p-3
                text-xs leading-5 text-red-300
              "
            >
              <ShieldAlert
                className="mt-0.5 h-4 w-4 shrink-0"
              />

              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={
              pending ||
              token.trim().length < 32
            }
            className="
              flex w-full items-center
              justify-center gap-2
              rounded-lg bg-teal-500
              px-4 py-3 text-sm font-semibold
              text-slate-950 transition
              hover:bg-teal-400
              disabled:cursor-not-allowed
              disabled:opacity-40
            "
          >
            {pending ? (
              <LoaderCircle
                className="h-4 w-4 animate-spin"
              />
            ) : (
              <ShieldCheck className="h-4 w-4" />
            )}

            {pending
              ? "Verifying session"
              : "Unlock workspace"}
          </button>
        </form>

        <div
          className="
            mt-6 border-t border-slate-800
            pt-4 text-xs leading-5 text-slate-500
          "
        >
          Credentials remain in application memory.
          Refreshing the browser locks the workspace.

          <p className="mt-2">
            Development authentication only.
            Automatic operational actions are disabled.
          </p>
        </div>
      </div>
    </section>
  );
}
