import { create } from "zustand";
import { NetworkError, submitOrder, type OrderPayload } from "../lib/api";
import { idbAdd, idbDelete, idbGetAll, idbPutValue } from "../lib/idb";
import { useSessionStore } from "./session";

export type QueuedOrder = {
  id: number;
  slug: string;
  payload: OrderPayload;
  createdAt: number;
  attempts: number;
  lastError: string | null;
};

type OutboxState = {
  items: QueuedOrder[];
  sending: boolean;
  error: string | null;
  refresh: () => Promise<void>;
  enqueue: (slug: string, payload: OrderPayload) => Promise<void>;
  flush: () => Promise<string | null>;
  discard: (id: number) => Promise<void>;
};

export const useOutboxStore = create<OutboxState>((set, get) => ({
  items: [],
  sending: false,
  error: null,

  refresh: async () => {
    const items = await idbGetAll<QueuedOrder>("outbox");
    set({ items: items.sort((a, b) => a.id - b.id) });
  },

  enqueue: async (slug, payload) => {
    const record = {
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

  flush: async () => {
    if (get().sending) return null;
    const queue = get().items;
    if (queue.length === 0) return null;

    set({ sending: true, error: null });
    let lastSessionId: string | null = null;

    try {
      for (const item of queue) {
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
