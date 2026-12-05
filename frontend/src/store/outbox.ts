import { create } from "zustand";
import { NetworkError, submitOrder, type OrderPayload } from "../lib/api";
import { idbAdd, idbDelete, idbGetAll, idbPutValue } from "../lib/idb";
import { VISIT_ID, VISIT_TTL_MS, useSessionStore } from "./session";

export type QueuedOrder = {
  id: number;
  /** The visit that queued the order; another diner's queue is never replayed. */
  visitId: string;
  slug: string;
  payload: OrderPayload;
  createdAt: number;
  attempts: number;
  lastError: string | null;
};

/** The menu an order belongs to, so it is only drained from its own page. */
export type OutboxContext = {
  slug: string;
  mode: "dine_in" | "takeaway";
  tableToken: string | null;
};

type OutboxState = {
  items: QueuedOrder[];
  sending: boolean;
  error: string | null;
  refresh: () => Promise<void>;
  enqueue: (slug: string, payload: OrderPayload) => Promise<void>;
  flush: (context?: OutboxContext) => Promise<string | null>;
  discard: (id: number) => Promise<void>;
};

/** Only this visit's orders may ever be shown, retried or auto-sent. */
function belongsToThisVisit(item: QueuedOrder): boolean {
  return item.visitId === VISIT_ID;
}

function matchesContext(item: QueuedOrder, context: OutboxContext): boolean {
  return (
    item.slug === context.slug &&
    item.payload.mode === context.mode &&
    (item.payload.table_token ?? null) === context.tableToken
  );
}

export const useOutboxStore = create<OutboxState>((set, get) => ({
  items: [],
  sending: false,
  error: null,

  refresh: async () => {
    const records = await idbGetAll<QueuedOrder>("outbox");
    const mine = records.filter(belongsToThisVisit);
    // A visit older than the session TTL is over, so its unsent orders can
    // never be resumed: drop them. Younger foreign records are left alone (a
    // second tab may still be retrying them) but stay out of active state, so
    // they are never loaded or auto-submitted by this visit.
    const stale = records.filter(
      (record) =>
        !belongsToThisVisit(record) &&
        Number.isFinite(record.createdAt) &&
        Date.now() - record.createdAt > VISIT_TTL_MS,
    );
    await Promise.all(stale.map((record) => idbDelete("outbox", record.id)));
    set({ items: mine.sort((a, b) => a.id - b.id) });
  },

  enqueue: async (slug, payload) => {
    const record = {
      visitId: VISIT_ID,
      slug,
      payload,
      createdAt: Date.now(),
      attempts: 0,
      lastError: null,
    };
    // Deliberately no catch: if the write fails (private mode, quota) the
    // caller must hear about it and keep the cart instead of losing the order.
    await idbAdd("outbox", record);
    await get().refresh();
  },

  flush: async (context) => {
    if (get().sending) return null;
    const queue = get()
      .items.filter(belongsToThisVisit)
      .filter((item) => !context || matchesContext(item, context));
    if (queue.length === 0) return null;

    set({ sending: true, error: null });
    let lastSessionId: string | null = null;

    try {
      for (const item of queue) {
        if (!belongsToThisVisit(item)) continue;
        try {
          const result = await submitOrder(item.slug, item.payload);
          await idbDelete("outbox", item.id);
          lastSessionId = result.session_id;
          useSessionStore.getState().setActive({
            id: result.session_id,
            slug: item.slug,
            mode: item.payload.mode,
            tableToken: item.payload.table_token ?? null,
            createdAt: Date.now(),
          });
        } catch (error) {
          if (error instanceof NetworkError) break;
          // A refused order must not be retried forever; keep it visible with
          // the reason so the diner can fix or discard it.
          await idbPutValue("outbox", {
            ...item,
            attempts: item.attempts + 1,
            lastError: error instanceof Error ? error.message : "Refused",
          });
          set({ error: error instanceof Error ? error.message : "Refused" });
          break;
        }
      }
    } finally {
      set({ sending: false });
      await get().refresh();
    }

    return lastSessionId;
  },

  discard: async (id) => {
    await idbDelete("outbox", id);
    await get().refresh();
  },
}));
