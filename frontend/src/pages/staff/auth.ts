import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import { login, type Role, type StaffUser } from "./staffApi";

export type StaffSession = {
  token: string;
  user: StaffUser;
  restaurant: { id: string; name: string; slug: string };
};

type AuthState = {
  session: StaffSession | null;
  notice: string | null;
  signIn: (slug: string, email: string, password: string) => Promise<void>;
  signOut: (notice?: string) => void;
  clearNotice: () => void;
};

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
            },
            restaurant: {
              id: result.restaurant.id,
              name: result.restaurant.name,
              slug: result.restaurant.slug,
            },
          },
          notice: null,
        });
      },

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
