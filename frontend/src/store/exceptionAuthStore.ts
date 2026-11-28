
import { create } from "zustand";

import type {
  ExceptionSession,
} from "../types/exceptions";

interface ExceptionAuthState {
  token: string | null;

  session: ExceptionSession | null;

  sessionEpoch: number;

  unlock: (
    token: string,
    session: ExceptionSession,
  ) => void;

  lock: () => void;
}

export const useExceptionAuthStore =
  create<ExceptionAuthState>((set) => ({
    token: null,

    session: null,

    sessionEpoch: 0,

    unlock: (token, session) =>
      set((state) => ({
        token: token.trim(),

        session,

        sessionEpoch: state.sessionEpoch + 1,
      })),

    lock: () =>
      set((state) => ({
        token: null,

        session: null,

        sessionEpoch: state.sessionEpoch + 1,
      })),
  }));
