import { create } from "zustand";
import { persist } from "zustand/middleware";

export type ActiveSession = {
  id: string;
  slug: string;
  mode: "dine_in" | "takeaway";
  tableToken: string | null;
  createdAt: number;
};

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
