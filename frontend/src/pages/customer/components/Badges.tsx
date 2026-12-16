import type { Lang } from "../../../lib/i18n";
import { allergenLabel, dietaryLabel, tagTone } from "../filters";

export function dietKind(tags: string[]): "veg" | "non-veg" | null {
  if (tags.includes("NON_VEG")) return "non-veg";
  if (tags.includes("VEGAN") || tags.includes("VEGETARIAN")) return "veg";
  return null;
}

/** Standard Indian-style food mark: green square dot for veg, brown for non-veg. */
export function VegMark({
  tags,
  label,
  className = "",
}: {
  tags: string[];
  label?: string;
  className?: string;
}) {
  const kind = dietKind(tags);
  if (!kind) return null;
  const veg = kind === "veg";
  return (
    <span
      title={label ?? (veg ? "Veg" : "Non-veg")}
      aria-label={label ?? (veg ? "Veg" : "Non-veg")}
      role="img"
      className={`inline-flex h-5 w-5 shrink-0 items-center justify-center rounded-[5px] bg-white shadow-sm ring-1 ${
        veg ? "ring-emerald-600/70" : "ring-rose-700/70"
      } ${className}`}
    >
      {veg ? (
        <span className="h-2.5 w-2.5 rounded-full bg-emerald-600" />
      ) : (
        <span className="h-0 w-0 border-x-[5px] border-b-[9px] border-x-transparent border-b-rose-700" />
      )}
    </span>
  );
}

export function DietBadges({
  tags,
  lang,
  max = 4,
}: {
  tags: string[];
  lang: Lang;
  max?: number;
}) {
  if (tags.length === 0) return null;
  const shown = tags.slice(0, max);
  const extra = tags.length - shown.length;

  return (
    <ul className="flex flex-wrap gap-1">
      {shown.map((tag) => (
        <li
          key={tag}
          className={`rounded-full px-2 py-0.5 text-xs font-semibold ring-1 ring-inset ${tagTone(tag)}`}
        >
          {dietaryLabel(tag, lang)}
        </li>
      ))}
      {extra > 0 ? (
        <li className="rounded-full bg-stone-100 px-2 py-0.5 text-xs font-semibold text-stone-500 ring-1 ring-inset ring-stone-500/10">
          +{extra}
        </li>
      ) : null}
    </ul>
  );
}

export function AllergenWarning({
  allergens,
  label,
  compact = false,
}: {
  allergens: string[];
  label: string;
  compact?: boolean;
}) {
  if (allergens.length === 0) return null;

  return (
    <p
      className={`flex max-w-full items-center gap-1 rounded-md bg-amber-50 text-amber-900 ${
        compact ? "min-w-0 px-2 py-0.5 text-[11px]" : "items-start rounded-lg px-2.5 py-2 text-sm"
      }`}
    >
      <svg
        viewBox="0 0 20 20"
        className="h-3.5 w-3.5 shrink-0 text-amber-600"
        fill="currentColor"
        aria-hidden="true"
      >
        <path d="M10 2.5 18 17H2L10 2.5Zm0 4.2a.9.9 0 0 0-.9.9v4a.9.9 0 1 0 1.8 0v-4a.9.9 0 0 0-.9-.9Zm0 7.1a1 1 0 1 0 0 2 1 1 0 0 0 0-2Z" />
      </svg>
      <span className={compact ? "min-w-0 truncate" : undefined}>
        <span className="font-semibold">{label}: </span>
        {allergens.map(allergenLabel).join(", ")}
      </span>
    </p>
  );
}
