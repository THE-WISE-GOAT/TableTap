import { create } from "zustand";
import { fetchMenuContext, NetworkError, type MenuContext } from "../lib/api";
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
  load: (slug: string, options: LoadOptions) => Promise<void>;
};

export function menuCacheKey(
  slug: string,
  mode: "dine_in" | "takeaway",
  tableToken: string | null,
): string {
  return `${slug}|${mode}|${tableToken ?? ""}`;
}

export const useMenuStore = create<MenuState>((set) => ({
  menu: null,
  status: "idle",
  error: null,
  fromCache: false,
  cachedAt: null,

  load: async (slug, options) => {
    set({ status: "loading", error: null });

    const key = menuCacheKey(slug, options.mode, options.tableToken ?? null);

    try {
      const menu = await fetchMenuContext(slug, options);
      const cachedAt = Date.now();
      set({ menu, status: "ready", error: null, fromCache: false, cachedAt });
      // The first successful fetch is what makes the menu browsable offline.
      void idbPut("menus", key, { menu, cachedAt } satisfies CachedMenu);
    } catch (error) {
      if (error instanceof NetworkError) {
        const cached = await idbGet<CachedMenu>("menus", key);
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
      set({
        status: "error",
        error: error instanceof Error ? error.message : "Something went wrong.",
      });
    }
  },
}));
