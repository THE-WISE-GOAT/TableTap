/**
 * Per-restaurant theming.
 *
 * Tailwind's `brand-*` and `accent-*` colours read RGB channel variables, so a
 * tenant's saved `primary_color` / `accent_color` can re-skin every existing
 * `bg-brand-600`, `text-brand-700`, focus ring and border without a second
 * stylesheet. Shades are mixed in sRGB, which is accurate enough for UI tints.
 */

export type Branding = {
  primary_color?: string | null;
  accent_color?: string | null;
};

const DEFAULT_PRIMARY = "#ea580c";
const DEFAULT_ACCENT = "#0f766e";

export const BRANDING_DEFAULTS = {
  primary: DEFAULT_PRIMARY,
  accent: DEFAULT_ACCENT,
};

type RGB = { r: number; g: number; b: number };

const HEX_RE = /^#([0-9a-f]{6})$/i;

function toRgb(hex: string, fallback: string): RGB {
  const value = HEX_RE.test(hex.trim()) ? hex.trim() : fallback;
  return {
    r: parseInt(value.slice(1, 3), 16),
    g: parseInt(value.slice(3, 5), 16),
    b: parseInt(value.slice(5, 7), 16),
  };
}

/** Mix with white (amount > 0) or black (amount < 0), clamped to 0..1. */
function mix(rgb: RGB, amount: number): RGB {
  const target = amount >= 0 ? 255 : 0;
  const weight = Math.abs(amount);
  const channel = (value: number) =>
    Math.round(value + (target - value) * weight);
  return {
    r: channel(rgb.r),
    g: channel(rgb.g),
    b: channel(rgb.b),
  };
}

function css(rgb: RGB): string {
  return `${rgb.r} ${rgb.g} ${rgb.b}`;
}

export function brandShades(primaryHex: string): Record<string, string> {
  const base = toRgb(primaryHex, DEFAULT_PRIMARY);
  return {
    50: css(mix(base, 0.94)),
    100: css(mix(base, 0.88)),
    200: css(mix(base, 0.76)),
    300: css(mix(base, 0.58)),
    400: css(mix(base, 0.3)),
    500: css(mix(base, 0.12)),
    600: css(base),
    700: css(mix(base, -0.18)),
    800: css(mix(base, -0.34)),
    900: css(mix(base, -0.48)),
  };
}

/** Apply a restaurant's colours to the whole document. */
export function applyBranding(branding?: Branding | null): void {
  if (typeof document === "undefined") return;
  const root = document.documentElement;
  const primary = branding?.primary_color || DEFAULT_PRIMARY;
  const accent = branding?.accent_color || DEFAULT_ACCENT;

  for (const [shade, value] of Object.entries(brandShades(primary))) {
    root.style.setProperty(`--brand-${shade}`, value);
  }
  const accentRgb = toRgb(accent, DEFAULT_ACCENT);
  root.style.setProperty("--accent-400", css(mix(accentRgb, 0.3)));
  root.style.setProperty("--accent-500", css(mix(accentRgb, 0.15)));
  root.style.setProperty("--accent-600", css(accentRgb));
  root.style.setProperty("--tenant-primary", primary);
  root.style.setProperty("--tenant-accent", accent);
}

export function resetBranding(): void {
  applyBranding(null);
}

export function monogram(name: string | null | undefined): string {
  if (!name) return "TT";
  const words = name.trim().split(/\s+/).filter(Boolean);
  if (words.length === 0) return "TT";
  if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
  return (words[0][0] + words[1][0]).toUpperCase();
}
