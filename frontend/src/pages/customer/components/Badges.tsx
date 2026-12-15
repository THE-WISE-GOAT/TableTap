import type { Lang } from "../../../lib/i18n";
import { allergenLabel, dietaryLabel, tagTone } from "../filters";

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
          className={`rounded-full px-2 py-0.5 text-[11px] font-semibold ring-1 ring-inset ${tagTone(tag)}`}
        >
          {dietaryLabel(tag, lang)}
        </li>
      ))}
      {extra > 0 ? (
        <li className="rounded-full bg-stone-100 px-2 py-0.5 text-[11px] font-semibold text-stone-500 ring-1 ring-inset ring-stone-500/10">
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
      className={`flex items-start gap-1 rounded-lg bg-amber-50 text-amber-900 ${
        compact ? "px-1.5 py-1 text-[11px]" : "px-2.5 py-2 text-xs"
      }`}
    >
      <svg
        viewBox="0 0 20 20"
        className="mt-px h-3.5 w-3.5 shrink-0 text-amber-600"
        fill="currentColor"
        aria-hidden="true"
      >
        <path d="M10 2.5 18 17H2L10 2.5Zm0 4.2a.9.9 0 0 0-.9.9v4a.9.9 0 1 0 1.8 0v-4a.9.9 0 0 0-.9-.9Zm0 7.1a1 1 0 1 0 0 2 1 1 0 0 0 0-2Z" />
      </svg>
      <span>
        <span className="font-semibold">{label}: </span>
        {allergens.map(allergenLabel).join(", ")}
      </span>
    </p>
  );
}
