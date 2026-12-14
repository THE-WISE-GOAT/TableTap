import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import { login, type Role, type StaffUser } from "./staffApi";

export type StaffSession = {
  token: string;
  user: StaffUser;
  restaurant: {
    id: string;
    name: string;
    slug: string;
    primary_color?: string;
    accent_color?: string;
    logo_url?: string | null;
  };
};

type AuthState = {
  session: StaffSession | null;
  notice: string | null;
  signIn: (slug: string, email: string, password: string) => Promise<void>;
  adopt: (session: StaffSession) => void;
  updateUser: (user: Partial<StaffUser>) => void;
  updateToken: (token: string) => void;
  signOut: (notice?: string) => void;
  clearNotice: () => void;
};

/**
 * Hand-off key for the Superadmin "View as Admin" demo.
 *
 * `sessionStorage` is per tab, so the new tab cannot read the platform's
 * session. The platform writes a ready staff session here and the admin app
 * adopts it once, then removes it.
 */
export const STAFF_BOOTSTRAP_KEY = "tabletap:staff-bootstrap";

/**
 * Tokens live in `sessionStorage`, not `localStorage`: the counter tablet is
 * shared, and closing the tab ends the shift. Tokens expire after 15 minutes
 * anyway, and a 401 signs the tab out with a visible message.
 */
export const useStaffAuth = create<AuthState>()(
  persist(
    (set) => ({
      session: null,
      notice: null,

      signIn: async (slug, email, password) => {
        const result = await login(slug, email, password);
        set({
          session: {
            token: result.access_token,
            user: {
              id: result.user.id,
              full_name: result.user.full_name,
              email: result.user.email,
              role: result.user.role,
              avatar_url: result.user.avatar_url ?? null,
            },
            restaurant: {
              id: result.restaurant.id,
              name: result.restaurant.name,
              slug: result.restaurant.slug,
              primary_color: result.restaurant.primary_color,
              accent_color: result.restaurant.accent_color,
              logo_url: result.restaurant.logo_url,
            },
          },
          notice: null,
        });
      },

      adopt: (session) => set({ session, notice: null }),
      updateUser: (user) =>
        set((state) =>
          state.session
            ? {
                session: {
                  ...state.session,
                  user: { ...state.session.user, ...user },
                },
              }
            : {},
        ),
      updateToken: (token) =>
        set((state) =>
          state.session
            ? { session: { ...state.session, token } }
            : {},
        ),
      signOut: (notice) => set({ session: null, notice: notice ?? null }),
      clearNotice: () => set({ notice: null }),
    }),
    {
      name: "tabletap:staff-session",
      storage: createJSONStorage(() => sessionStorage),
      partialize: (state) => ({ session: state.session }),
    },
  ),
);

export function isAdmin(role: Role): boolean {
  return role === "ADMIN";
}

/**
 * Adopt a session written by the platform's demo button, once.
 * A malformed entry is discarded instead of breaking the login screen.
 */
function consumeBootstrap(): void {
  if (typeof window === "undefined") return;
  let raw: string | null = null;
  try {
    raw = window.localStorage.getItem(STAFF_BOOTSTRAP_KEY);
  } catch {
    return;
  }
  if (!raw) return;
  try {
    window.localStorage.removeItem(STAFF_BOOTSTRAP_KEY);
  } catch {
    // Storage can be disabled; the session simply will not be adopted.
  }

  try {
    const parsed = JSON.parse(raw) as StaffSession;
    if (
      typeof parsed?.token === "string" &&
      typeof parsed?.user?.email === "string" &&
      typeof parsed?.restaurant?.slug === "string"
    ) {
      useStaffAuth.getState().adopt(parsed);
    }
  } catch {
    // Ignore an invalid hand-off.
  }
}

consumeBootstrap();
