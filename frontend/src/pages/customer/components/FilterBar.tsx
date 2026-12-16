import { translate, type Lang } from "../../../lib/i18n";

export type CategoryOption = {
  id: string;
  name: string;
  name_ne: string | null;
  count: number;
};

type FilterBarProps = {
  lang: Lang;
  query: string;
  onQuery: (value: string) => void;
  filterCount: number;
  onOpenFilters: () => void;
  resultCount: number;
  onReset: () => void;
};

/**
 * Search and the Filters button. Category and view navigation live in the
 * BrowseNav row below so the menu has one clear sticky jump bar.
 */
export function FilterBar({
  lang,
  query,
  onQuery,
  filterCount,
  onOpenFilters,
  resultCount,
  onReset,
}: FilterBarProps) {
  const t = (key: Parameters<typeof translate>[1]) => translate(lang, key);
  const hasActive = Boolean(query.trim()) || filterCount > 0;

  return (
    <div className="space-y-2">
      <div className="flex gap-2">
        <div className="relative min-w-0 flex-1 lg:max-w-[420px]">
          <svg
            viewBox="0 0 20 20"
            className="pointer-events-none absolute left-3.5 top-1/2 h-5 w-5 -translate-y-1/2 text-stone-400"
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
            className="w-full rounded-xl border border-stone-200 bg-white py-2.5 pl-11 pr-10 text-base shadow-sm outline-none placeholder:text-stone-400 focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 dark:border-stone-700 dark:bg-stone-800"
          />
          {query ? (
            <button
              type="button"
              onClick={() => onQuery("")}
              className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded-full p-1.5 text-stone-400 hover:bg-stone-100 dark:hover:bg-stone-700"
              aria-label="Clear search"
            >
              <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" aria-hidden="true">
                <path d="M5 5l10 10M15 5L5 15" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
              </svg>
            </button>
          ) : null}
        </div>

        <button
          type="button"
          onClick={onOpenFilters}
          aria-haspopup="dialog"
          aria-label={filterCount > 0 ? `${t("filters")} (${filterCount})` : t("filters")}
          className={`relative inline-flex shrink-0 items-center gap-1.5 rounded-xl border px-3.5 text-sm font-semibold shadow-sm transition ${
            filterCount > 0
              ? "border-brand-600 bg-brand-50 text-brand-800 dark:bg-brand-900/40 dark:text-brand-200"
              : "border-stone-200 bg-white text-stone-700 dark:border-stone-700 dark:bg-stone-800 dark:text-stone-200"
          }`}
        >
          <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" aria-hidden="true">
            <path d="M3 5h14M6 10h8M8.5 15h3" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" />
          </svg>
          {t("filters")}
          {filterCount > 0 ? (
            <span className="flex h-4 min-w-4 items-center justify-center rounded-full bg-brand-600 px-1 text-[11px] font-bold text-white">
              {filterCount}
            </span>
          ) : null}
        </button>
      </div>

      {hasActive ? (
        <div className="flex items-center justify-between gap-2 text-[12px] text-stone-500" aria-live="polite">
          <span>
            {resultCount} {t("items")}
          </span>
          <button
            type="button"
            onClick={onReset}
            className="font-semibold text-brand-700 underline-offset-2 hover:underline dark:text-brand-300"
          >
            {t("clearFilters")}
          </button>
        </div>
      ) : null}
    </div>
  );
}
