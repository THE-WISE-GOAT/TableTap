import { create } from "zustand";

export type ThemeMode = "system" | "light" | "dark";

const STORAGE_KEY = "tabletap-theme";
const DARK_QUERY = "(prefers-color-scheme: dark)";

function storedMode(): ThemeMode {
  try {
    const value = localStorage.getItem(STORAGE_KEY);
    if (value === "light" || value === "dark" || value === "system") return value;
  } catch {
    // Storage may be blocked in private mode; fall back to the system.
  }
  return "system";
}

function systemPrefersDark(): boolean {
  return (
    typeof window !== "undefined" &&
    typeof window.matchMedia === "function" &&
    window.matchMedia(DARK_QUERY).matches
  );
}

function resolvedDark(mode: ThemeMode): boolean {
  return mode === "dark" || (mode === "system" && systemPrefersDark());
}

function apply(mode: ThemeMode): void {
  if (typeof document === "undefined") return;
  const dark = resolvedDark(mode);
  const root = document.documentElement;
  root.classList.toggle("dark", dark);
  root.style.colorScheme = dark ? "dark" : "light";
}

type ThemeState = {
  mode: ThemeMode;
  setMode: (mode: ThemeMode) => void;
  cycle: () => void;
};

const ORDER: ThemeMode[] = ["system", "light", "dark"];

export const useTheme = create<ThemeState>((set, get) => ({
  mode: storedMode(),

  setMode: (mode) => {
    set({ mode });
    try {
      localStorage.setItem(STORAGE_KEY, mode);
    } catch {
      // The choice still applies for this visit.
    }
    apply(mode);
  },

  cycle: () => {
    const next = ORDER[(ORDER.indexOf(get().mode) + 1) % ORDER.length];
    get().setMode(next);
  },
}));

/**
 * Apply the saved choice and keep `system` in sync with the OS.
 *
 * Called once from `main.tsx`; the inline script in `index.html` has already
 * applied the class before first paint, so this only wires up live changes.
 */
export function initTheme(): void {
  apply(useTheme.getState().mode);
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return;
  }
  const media = window.matchMedia(DARK_QUERY);
  const onChange = () => {
    if (useTheme.getState().mode === "system") apply("system");
  };
  if (typeof media.addEventListener === "function") {
    media.addEventListener("change", onChange);
  } else {
    media.addListener(onChange);
  }
}
