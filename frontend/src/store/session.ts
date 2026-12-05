import { create } from "zustand";
import { persist } from "zustand/middleware";

export type ActiveSession = {
  id: string;
  slug: string;
  mode: "dine_in" | "takeaway";
  tableToken: string | null;
  createdAt: number;
  /** The tab-scoped visit that owns this session (see `VISIT_ID`). */
  visitId: string;
};

/** What a caller creates when an order is accepted; the store stamps the visit. */
export type SessionDraft = Omit<ActiveSession, "visitId">;

/** The route-derived identity of a menu: one tenant, one mode, one table. */
export type SessionContext = Pick<ActiveSession, "slug" | "mode" | "tableToken">;

/** A visit (and the session it started) older than this is treated as over. */
export const VISIT_TTL_MS = 4 * 60 * 60 * 1000;

const VISIT_KEY = "tabletap:visit";

function randomId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 10)}`;
}

/** A reload continues the current visit; any other navigation starts a new one. */
function isReload(): boolean {
  try {
    const [entry] = performance.getEntriesByType(
      "navigation",
    ) as PerformanceNavigationTiming[];
    return entry?.type === "reload";
  } catch {
    return false;
  }
}

/**
 * The visit this page load belongs to. It survives a refresh, so a diner keeps
 * their order mid-meal, but not a new navigation: the next diner who scans the
 * same permanent QR card (or reopens the takeaway menu) gets a clean visit.
 */
function startOrResumeVisit(): string {
  let stored: string | null = null;
  try {
    stored = sessionStorage.getItem(VISIT_KEY);
  } catch {
    // Storage can be blocked; every load then counts as its own visit.
  }
  if (isReload() && stored) return stored;

  const visitId = randomId();
  try {
    sessionStorage.setItem(VISIT_KEY, visitId);
  } catch {
    // A non-persistent visit is safe, just less resumable.
  }
  return visitId;
}

export const VISIT_ID = startOrResumeVisit();

function isFresh(session: Pick<ActiveSession, "createdAt">): boolean {
  return (
    Number.isFinite(session.createdAt) &&
    Date.now() - session.createdAt < VISIT_TTL_MS
  );
}

/**
 * A persisted session may only be hydrated by the visit that created it, and
 * only while it is fresh. Anything else — another diner, another table, a
 * completed visit, a session stored before visits existed — is dropped, so a
 * static QR link can never resurrect a previous customer's order or bill.
 */
function isOwnedByThisVisit(value: unknown): value is ActiveSession {
  if (!value || typeof value !== "object") return false;
  const session = value as Partial<ActiveSession>;
  return (
    typeof session.id === "string" &&
    typeof session.slug === "string" &&
    (session.mode === "dine_in" || session.mode === "takeaway") &&
    (session.tableToken === null || typeof session.tableToken === "string") &&
    typeof session.createdAt === "number" &&
    isFresh({ createdAt: session.createdAt }) &&
    session.visitId === VISIT_ID
  );
}

/** `${slug}:${mode}:${tableToken ?? "takeaway"}` — the session's menu owner. */
export function sessionContextKey(context: SessionContext): string {
  return `${context.slug}:${context.mode}:${context.tableToken ?? "takeaway"}`;
}

/**
 * A session belongs to exactly one visit and one menu context. Every read
 * compares the stored tuple with the current route, so a shared phone never
 * shows a previous diner's order or bill controls.
 */
export function sessionMatches(
  session: ActiveSession | null | undefined,
  context: SessionContext,
): session is ActiveSession {
  if (!isOwnedByThisVisit(session)) return false;
  return sessionContextKey(session) === sessionContextKey(context);
}

type SessionState = {
  active: ActiveSession | null;
  setActive: (session: SessionDraft) => void;
  clear: () => void;
};

let droppedOnHydrate = false;

export const useSessionStore = create<SessionState>()(
  persist(
    (set) => ({
      active: null,
      // A caller cannot choose the visit: it always belongs to the page load
      // that accepted the order.
      setActive: (session) => set({ active: { ...session, visitId: VISIT_ID } }),
      clear: () => set({ active: null }),
    }),
    {
      name: "tabletap:session",
      // Do not auto-hydrate a session left behind by another visit.
      merge: (persisted, current) => {
        const stored = (persisted as { active?: unknown } | null | undefined)
          ?.active;
        if (isOwnedByThisVisit(stored)) return { ...current, active: stored };
        if (stored) droppedOnHydrate = true;
        return { ...current, active: null };
      },
      onRehydrateStorage: () => () => {
        if (!droppedOnHydrate) return;
        droppedOnHydrate = false;
        // Rewrite storage so the dropped session is not kept around. Deferred:
        // hydration runs synchronously while `useSessionStore` is still being
        // created, so the binding cannot be read yet.
        queueMicrotask(() => useSessionStore.setState({ active: null }));
      },
    },
  ),
);
