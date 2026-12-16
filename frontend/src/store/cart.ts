import { create } from "zustand";
import type { ActiveSession } from "./session";

type CartLine = {
  key: string;
  menuItemId: string;
  name: string;
  nameNe: string | null;
  quantity: number;
  unitPaisa: number;
  optionIds: string[];
  optionLabels: string[];
  spice: string | null;
  notes: string | null;
  dietaryTags: string[];
};

type CartState = {
  contextKey: string | null;
  lines: CartLine[];
  ensureContext: (key: string) => void;
  add: (line: CartLine) => void;
  setQuantity: (key: string, quantity: number) => void;
  remove: (key: string) => void;
  clear: () => void;
};

export type { CartLine };

export const useCartStore = create<CartState>((set) => ({
  contextKey: null,
  lines: [],

  ensureContext: (key) =>
    set((state) =>
      state.contextKey === key ? state : { contextKey: key, lines: [] },
    ),

  add: (line) =>
    set((state) => {
      const existing = state.lines.find((l) => l.key === line.key);
      if (!existing) return { lines: [...state.lines, line] };
      return {
        lines: state.lines.map((l) =>
          l.key === line.key
            ? { ...l, quantity: Math.min(l.quantity + line.quantity, 99) }
            : l,
        ),
      };
    }),

  setQuantity: (key, quantity) =>
    set((state) => {
      if (quantity <= 0) {
        return { lines: state.lines.filter((l) => l.key !== key) };
      }
      return {
        lines: state.lines.map((l) =>
          l.key === key ? { ...l, quantity: Math.min(quantity, 99) } : l,
        ),
      };
    }),

  remove: (key) => set((state) => ({ lines: state.lines.filter((l) => l.key !== key) })),

  clear: () => set({ lines: [] }),
}));

export function cartCount(lines: CartLine[]): number {
  return lines.reduce((sum, line) => sum + line.quantity, 0);
}

export function cartTotalPaisa(lines: CartLine[]): number {
  return lines.reduce((sum, line) => sum + line.unitPaisa * line.quantity, 0);
}

export type { ActiveSession };
