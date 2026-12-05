import { create } from "zustand";
import { persist } from "zustand/middleware";
import type { Lang } from "../lib/i18n";

type PreferencesState = {
  lang: Lang;
  dataSaver: boolean;
  setLang: (lang: Lang) => void;
  toggleDataSaver: () => void;
};

export const usePreferences = create<PreferencesState>()(
  persist(
    (set) => ({
      lang: "en",
      dataSaver: false,
      setLang: (lang) => set({ lang }),
      toggleDataSaver: () => set((state) => ({ dataSaver: !state.dataSaver })),
    }),
    { name: "tabletap:preferences" },
  ),
);
