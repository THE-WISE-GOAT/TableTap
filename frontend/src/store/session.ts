import { create } from "zustand";
import { persist } from "zustand/middleware";

export type ActiveSession = {
  id: string;
  slug: string;
  mode: "dine_in" | "takeaway";
  tableToken: string | null;
  createdAt: number;
};

/** The route-derived identity of a menu: one tenant, one mode, one table. */
export type SessionContext = Pick<ActiveSession, "slug" | "mode" | "tableToken">;

/** `${slug}:${mode}:${tableToken ?? "takeaway"}` — the session's owner. */
export function sessionContextKey(context: SessionContext): string {
  return `${context.slug}:${context.mode}:${context.tableToken ?? "takeaway"}`;
}

/**
 * A persisted session belongs to exactly one menu context. On a shared phone a
 * diner at another restaurant (or another table) must never see it, so every
 * read compares the stored tuple with the current route.
 */
export function sessionMatches(
  session: ActiveSession | null | undefined,
  context: SessionContext,
): session is ActiveSession {
  if (!session) return false;
  return sessionContextKey(session) === sessionContextKey(context);
}

type SessionState = {
  active: ActiveSession | null;
  setActive: (session: ActiveSession) => void;
  clear: () => void;
};

export const useSessionStore = create<SessionState>()(
  persist(
    (set) => ({
      active: null,
      setActive: (session) => set({ active: session }),
      clear: () => set({ active: null }),
    }),
    { name: "tabletap:session" },
  ),
);
