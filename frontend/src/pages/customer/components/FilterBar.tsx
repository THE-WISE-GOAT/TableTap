import type { DietFilterId } from "../filters";
import { DIET_FILTERS } from "../filters";
import { translate, type Lang } from "../../../lib/i18n";

type FilterBarProps = {
  lang: Lang;
  query: string;
  onQuery: (value: string) => void;
  active: DietFilterId[];
  onToggle: (id: DietFilterId) => void;
  resultCount: number;
};

export function FilterBar({
  lang,
  query,
  onQuery,
  active,
  onToggle,
  resultCount,
}: FilterBarProps) {
  const t = (key: Parameters<typeof translate>[1]) => translate(lang, key);

  return (
    <div className="space-y-2.5">
      <div className="relative">
        <svg
          viewBox="0 0 20 20"
          className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400"
          fill="none"
          aria-hidden="true"
        >
          <circle cx="9" cy="9" r="5.5" stroke="currentColor" strokeWidth="1.6" />
          <path d="m13.5 13.5 3 3" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
        </svg>
        <input
          type="search"
          inputMode="search"
          value={query}
          onChange={(event) => onQuery(event.target.value)}
          placeholder={t("search")}
          aria-label={t("search")}
          className="w-full rounded-xl border border-stone-200 bg-white py-2.5 pl-9 pr-9 text-sm shadow-sm outline-none placeholder:text-stone-400 focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20"
        />
        {query ? (
          <button
            type="button"
            onClick={() => onQuery("")}
            className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded-full p-1.5 text-stone-400 hover:bg-stone-100"
            aria-label="Clear search"
          >
            <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" aria-hidden="true">
              <path d="M5 5l10 10M15 5L5 15" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
            </svg>
          </button>
        ) : null}
      </div>

      <div
        className="-mx-4 flex gap-2 overflow-x-auto px-4 pb-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
        role="group"
        aria-label="Dietary filters"
      >
        {DIET_FILTERS.map((filter) => {
          const selected = active.includes(filter.id);
          return (
            <button
              key={filter.id}
              type="button"
              aria-pressed={selected}
              onClick={() => onToggle(filter.id)}
              className={`shrink-0 rounded-full border px-3 py-1.5 text-xs font-medium transition ${
                selected
                  ? "border-brand-600 bg-brand-600 text-white shadow-sm"
                  : "border-stone-200 bg-white text-stone-600 active:bg-stone-50"
              }`}
            >
              {t(filter.labelKey)}
            </button>
          );
        })}
      </div>

      {active.length > 0 || query.trim() ? (
        <p className="text-[11px] text-stone-500" aria-live="polite">
          {resultCount} {t("items")}
        </p>
      ) : null}
    </div>
  );
}
