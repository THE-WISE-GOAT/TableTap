import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import { superadminLogin, type SuperadminUser } from "./superadminApi";

export type SuperadminSession = {
  token: string;
  admin: SuperadminUser;
};

type SuperadminAuthState = {
  session: SuperadminSession | null;
  signIn: (email: string, password: string) => Promise<void>;
  updateAdmin: (admin: Partial<SuperadminUser>) => void;
  updateToken: (token: string) => void;
  signOut: () => void;
};

/**
 * A completely separate identity from the tenant staff store.
 *
 * The key is different (`tabletap:superadmin-session`), the token carries
 * `scope=superadmin`, and the API rejects it on every tenant route. Signing
 * into the platform never replaces a restaurant admin's session.
 */
export const useSuperadminAuth = create<SuperadminAuthState>()(
  persist(
    (set) => ({
      session: null,

      signIn: async (email, password) => {
        const result = await superadminLogin(email.trim(), password);
        set({
          session: {
            token: result.access_token,
            admin: result.admin,
          },
        });
      },

      updateAdmin: (admin) =>
        set((state) =>
          state.session
            ? {
                session: {
                  ...state.session,
                  admin: { ...state.session.admin, ...admin },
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
      signOut: () => set({ session: null }),
    }),
    {
      name: "tabletap:superadmin-session",
      storage: createJSONStorage(() => sessionStorage),
      partialize: (state) => ({ session: state.session }),
    },
  ),
);
