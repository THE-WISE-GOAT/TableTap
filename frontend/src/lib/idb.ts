/**
 * Tiny promise wrapper over IndexedDB.
 *
 * Three object stores:
 *   menus    – last good menu context per slug/mode/table (offline browsing)
 *   outbox   – orders waiting for a connection (auto-increment id)
 *   sessions – last session snapshot for the bill drawer
 *
 * Private-mode Safari and some embedded webviews throw on `indexedDB.open`.
 * Cache helpers (menus, sessions) swallow that and behave as a cache miss,
 * but ``idbAdd`` rejects: a queued order that was not written must never look
 * like it was.
 */

const DB_NAME = "tabletap";
const DB_VERSION = 1;

export type StoreName = "menus" | "outbox" | "sessions";

let dbPromise: Promise<IDBDatabase> | null = null;

function openDb(): Promise<IDBDatabase> {
  if (dbPromise) return dbPromise;

  const opening = new Promise<IDBDatabase>((resolve, reject) => {
    if (typeof indexedDB === "undefined") {
      reject(new Error("IndexedDB unavailable"));
      return;
    }
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      if (!db.objectStoreNames.contains("menus")) db.createObjectStore("menus");
      if (!db.objectStoreNames.contains("sessions")) db.createObjectStore("sessions");
      if (!db.objectStoreNames.contains("outbox")) {
        db.createObjectStore("outbox", { keyPath: "id", autoIncrement: true });
      }
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error ?? new Error("IndexedDB error"));
    request.onblocked = () => reject(new Error("IndexedDB blocked"));
  });

  // Cache the guarded promise, not the raw one, so a failed open can be retried.
  dbPromise = opening.catch((error: unknown) => {
    dbPromise = null;
    throw error;
  });
  return dbPromise;
}

function run<T>(
  store: StoreName,
  mode: IDBTransactionMode,
  operation: (objectStore: IDBObjectStore) => IDBRequest<T>,
): Promise<T> {
  return openDb().then(
    (db) =>
      new Promise<T>((resolve, reject) => {
        const tx = db.transaction(store, mode);
        const request = operation(tx.objectStore(store));
        request.onsuccess = () => resolve(request.result);
        request.onerror = () => reject(request.error ?? new Error("IndexedDB error"));
      }),
  );
}

export async function idbGet<T>(store: StoreName, key: IDBValidKey): Promise<T | null> {
  try {
    const value = await run<T | undefined>(store, "readonly", (s) => s.get(key));
    return value ?? null;
  } catch {
    return null;
  }
}

export async function idbPut(
  store: StoreName,
  key: IDBValidKey,
  value: unknown,
): Promise<void> {
  try {
    await run(store, "readwrite", (s) => s.put(value, key));
  } catch {
    // A cache write failure must never break ordering.
  }
}

/**
 * Adds a record and returns its key. Rejects when the write fails, so callers
 * can keep the user's data (a cart must not be cleared for an order that was
 * never persisted).
 */
export async function idbAdd(store: StoreName, value: unknown): Promise<number> {
  return ((await run<IDBValidKey>(
    store,
    "readwrite",
    (s) => s.add(value),
  )) as number);
}

export async function idbPutValue(store: StoreName, value: unknown): Promise<void> {
  try {
    await run(store, "readwrite", (s) => s.put(value));
  } catch {
    // ignore
  }
}

export async function idbDelete(store: StoreName, key: IDBValidKey): Promise<void> {
  try {
    await run(store, "readwrite", (s) => s.delete(key));
  } catch {
    // ignore
  }
}

export async function idbGetAll<T>(store: StoreName): Promise<T[]> {
  try {
    const values = await run<T[]>(store, "readonly", (s) => s.getAll());
    return values ?? [];
  } catch {
    return [];
  }
}
