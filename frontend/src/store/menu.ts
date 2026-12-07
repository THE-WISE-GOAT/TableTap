import { create } from "zustand";
import {
  fetchMenuContext,
  NetworkError,
  subscriptionBlock,
  type MenuContext,
} from "../lib/api";
import { idbGet, idbPut } from "../lib/idb";

type LoadOptions = {
  mode: "dine_in" | "takeaway";
  tableToken?: string | null;
};

type CachedMenu = { menu: MenuContext; cachedAt: number };

type MenuState = {
  menu: MenuContext | null;
  status: "idle" | "loading" | "ready" | "error";
  error: string | null;
  fromCache: boolean;
  cachedAt: number | null;
  /** Set when the restaurant is suspended mid-visit (cutoff screen). */
  blocked: "GRACE_PERIOD" | "EXPIRED" | null;
  setBlocked: (blocked: "GRACE_PERIOD" | "EXPIRED") => void;
  /** Cache key of the menu in `menu` (null before the first load). */
  requestKey: string | null;
  /** Monotonic id of the latest load; older responses are discarded. */
  requestSeq: number;
  load: (slug: string, options: LoadOptions) => Promise<void>;
};

export function menuCacheKey(
  slug: string,
  mode: "dine_in" | "takeaway",
  tableToken: string | null,
): string {
  return `${slug}|${mode}|${tableToken ?? ""}`;
}

export const useMenuStore = create<MenuState>((set, get) => ({
  menu: null,
  status: "idle",
  error: null,
  fromCache: false,
  cachedAt: null,
  blocked: null,
  setBlocked: (blocked) => set({ blocked }),
  requestKey: null,
  requestSeq: 0,

  load: async (slug, options) => {
    const tableToken = options.tableToken ?? null;
    const key = menuCacheKey(slug, options.mode, tableToken);
    const seq = get().requestSeq + 1;
    const sameContext = get().requestKey === key;

    // When the route moves to another restaurant/table/mode, drop the previous
    // menu immediately: the old tenant's dishes and prices must not render for
    // even one frame while the new menu is in flight.
    set({
      requestSeq: seq,
      requestKey: key,
      status: "loading",
      error: null,
      blocked: null,
      menu: sameContext ? get().menu : null,
      fromCache: sameContext ? get().fromCache : false,
      cachedAt: sameContext ? get().cachedAt : null,
    });

    const isLatest = () => get().requestSeq === seq;

    try {
      const menu = await fetchMenuContext(slug, options);
      const cachedAt = Date.now();
      // Cache the payload under its own context key even if the diner has
      // already navigated on: it is valid for that key, never for the new one.
      void idbPut("menus", key, { menu, cachedAt } satisfies CachedMenu);
      if (!isLatest()) return;
      set({ menu, status: "ready", error: null, fromCache: false, cachedAt });
    } catch (error) {
      // A slow failure from an abandoned context must not clobber the menu the
      // diner is now looking at.
      if (!isLatest()) return;

      if (error instanceof NetworkError) {
        const cached = await idbGet<CachedMenu>("menus", key);
        if (!isLatest()) return;
        if (cached) {
          set({
            menu: cached.menu,
            status: "ready",
            error: null,
            fromCache: true,
            cachedAt: cached.cachedAt,
          });
          return;
        }
        set({
          status: "error",
          error:
            "You are offline and this menu has not been saved on this phone yet.",
        });
        return;
      }
      const block = subscriptionBlock(error);
      if (block) {
        set({ blocked: block, status: "error", error: null });
        return;
      }
      set({
        status: "error",
        error: error instanceof Error ? error.message : "Something went wrong.",
      });
    }
  },
}));
