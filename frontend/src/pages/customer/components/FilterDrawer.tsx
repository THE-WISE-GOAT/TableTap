import { translate, type Lang } from "../../../lib/i18n";
import {
  allergenLabel,
  DIET_FILTERS,
  type DietFilterId,
} from "../filters";
import { Sheet } from "./Sheet";

type FilterDrawerProps = {
  open: boolean;
  onClose: () => void;
  lang: Lang;
  active: DietFilterId[];
  onToggle: (id: DietFilterId) => void;
  avoidAllergens: string[];
  onToggleAllergen: (allergen: string) => void;
  allergens: string[];
  onClear: () => void;
  resultCount: number;
};

/**
 * All dietary, lifestyle and allergen choices in one place.
 *
 * The menu header keeps only food categories, so these filters no longer push
 * the primary navigation out of view. The button shows how many are active.
 */
export function FilterDrawer({
  open,
  onClose,
  lang,
  active,
  onToggle,
  avoidAllergens,
  onToggleAllergen,
  allergens,
  onClear,
  resultCount,
}: FilterDrawerProps) {
  const t = (key: Parameters<typeof translate>[1]) => translate(lang, key);
  const count = active.length + avoidAllergens.length;

  return (
    <Sheet
      open={open}
      onClose={onClose}
      title={t("filters")}
      subtitle={`${resultCount} ${t("items")}`}
      footer={
        <div className="flex gap-2">
          <button
            type="button"
            onClick={onClear}
            disabled={count === 0}
            className="flex-1 rounded-xl border border-stone-300 py-2.5 text-sm font-semibold text-stone-700 disabled:opacity-40 dark:border-stone-600 dark:text-stone-200"
          >
            {t("clearFilters")}
          </button>
          <button
            type="button"
            onClick={onClose}
            className="flex-[1.4] rounded-xl bg-brand-600 py-2.5 text-sm font-semibold text-white shadow-sm"
          >
            {t("showDishes")} ({resultCount})
          </button>
        </div>
      }
    >
      <section className="mt-4">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-stone-500">
          {t("dietLifestyle")}
        </h3>
        <div className="mt-2 grid grid-cols-2 gap-2">
          {DIET_FILTERS.map((filter) => {
            const selected = active.includes(filter.id);
            return (
              <button
                key={filter.id}
                type="button"
                aria-pressed={selected}
                onClick={() => onToggle(filter.id)}
                className={`flex items-center justify-between rounded-xl border px-3 py-2.5 text-left text-xs font-semibold transition ${
                  selected
                    ? "border-brand-600 bg-brand-50 text-brand-800 dark:bg-brand-900/40 dark:text-brand-200"
                    : "border-stone-200 text-stone-600 dark:border-stone-700 dark:text-stone-300"
                }`}
              >
                {t(filter.labelKey)}
                <span
                  className={`ml-2 flex h-4 w-4 shrink-0 items-center justify-center rounded-full text-[11px] ${
                    selected
                      ? "bg-brand-600 text-white"
                      : "border border-stone-300 dark:border-stone-600"
                  }`}
                  aria-hidden="true"
                >
                  {selected ? "✓" : ""}
                </span>
              </button>
            );
          })}
        </div>
      </section>

      <section className="mt-5">
        <h3 className="text-xs font-semibold uppercase tracking-wide text-stone-500">
          {t("avoidAllergens")}
        </h3>
        <p className="mt-1 text-[12px] text-stone-400">{t("avoidAllergensHint")}</p>
        {allergens.length === 0 ? (
          <p className="mt-2 text-[12px] text-stone-400">—</p>
        ) : (
          <div className="mt-2 flex flex-wrap gap-1.5">
            {allergens.map((allergen) => {
              const selected = avoidAllergens.includes(allergen);
              return (
                <button
                  key={allergen}
                  type="button"
                  aria-pressed={selected}
                  onClick={() => onToggleAllergen(allergen)}
                  className={`rounded-full border px-3 py-1.5 text-xs font-medium transition ${
                    selected
                      ? "border-red-600 bg-red-50 text-red-700 dark:bg-red-950/40 dark:text-red-300"
                      : "border-stone-200 text-stone-600 dark:border-stone-700 dark:text-stone-300"
                  }`}
                >
                  {allergenLabel(allergen)}
                </button>
              );
            })}
          </div>
        )}
      </section>
    </Sheet>
  );
}
