import { translate, type Lang } from "../../../lib/i18n";
import type { CategoryOption } from "./FilterBar";

export type BrowseView = "curated" | "all";

type BrowseNavProps = {
  lang: Lang;
  view: BrowseView;
  activeCategory: string;
  categories: CategoryOption[];
  totalCount: number;
  onView: (view: BrowseView) => void;
  onCategory: (id: string) => void;
};

/**
 * Sticky quick navigation for the menu: Curated Mix, All Menu, each category
 * with its dish count, and a compact "Jump to section" selector.
 */
export function BrowseNav({
  lang,
  view,
  activeCategory,
  categories,
  totalCount,
  onView,
  onCategory,
}: BrowseNavProps) {
  const t = (key: Parameters<typeof translate>[1]) => translate(lang, key);
  const selectedValue =
    activeCategory === "all" ? view : `cat:${activeCategory}`;

  const pill = (active: boolean) =>
    `shrink-0 rounded-full px-3.5 py-1.5 text-sm font-semibold transition-all duration-200 ease-out active:scale-95 ${active
      ? "bg-brand-600 text-white shadow-sm"
      : "bg-white text-stone-600 ring-1 ring-inset ring-stone-200 hover:bg-stone-50 dark:bg-stone-800 dark:text-stone-300 dark:ring-stone-700 dark:hover:bg-stone-700"
    }`;

  return (
    <div className="mt-2.5 flex items-center gap-2">
      <label className="shrink-0">
        <span className="sr-only">{t("jumpToSection")}</span>
        <select
          value={selectedValue}
          onChange={(event) => {
            const value = event.target.value;
            if (value === "curated" || value === "all") {
              onView(value);
            } else if (value.startsWith("cat:")) {
              onCategory(value.slice(4));
            }
          }}
          className="h-9 max-w-[9.5rem] rounded-xl border border-stone-200 bg-white px-2.5 text-sm font-semibold text-stone-700 shadow-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-500/20 dark:border-stone-700 dark:bg-stone-800 dark:text-stone-200 sm:max-w-[11rem]"
        >
          <option value="curated">{t("curatedMix")}</option>
          <option value="all">
            {t("allMenu")} ({totalCount})
          </option>
          {categories.map((category) => (
            <option key={category.id} value={`cat:${category.id}`}>
              {lang === "ne" && category.name_ne ? category.name_ne : category.name} ({category.count})
            </option>
          ))}
        </select>
      </label>

      <div
        role="group"
        aria-label={t("menuCategories")}
        className="-mr-4 flex min-w-0 flex-1 gap-1.5 overflow-x-auto pr-4 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden sm:mr-0 sm:pr-0"
      >
        <button
          type="button"
          aria-pressed={activeCategory === "all" && view === "curated"}
          onClick={() => onView("curated")}
          className={pill(activeCategory === "all" && view === "curated")}
        >
          {t("curatedMix")}
        </button>
        <button
          type="button"
          aria-pressed={activeCategory === "all" && view === "all"}
          onClick={() => onView("all")}
          className={pill(activeCategory === "all" && view === "all")}
        >
          {t("allMenu")}
          <span className="ml-1 text-xs opacity-70">{totalCount}</span>
        </button>
        <span aria-hidden="true" className="mx-0.5 my-1 w-px shrink-0 bg-stone-200 dark:bg-stone-700" />
        {categories.map((category) => {
          const selected = activeCategory === category.id;
          return (
            <button
              key={category.id}
              type="button"
              aria-pressed={selected}
              onClick={() => onCategory(category.id)}
              className={pill(selected)}
            >
              {lang === "ne" && category.name_ne ? category.name_ne : category.name}
              <span className="ml-1 text-xs opacity-70">{category.count}</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
