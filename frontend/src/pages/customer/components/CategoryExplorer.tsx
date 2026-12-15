import { useEffect, useRef } from "react";
import { translate, type Lang } from "../../../lib/i18n";

export type ExplorerCategory = {
  id: string;
  name: string;
  name_ne: string | null;
  count: number;
  image: string | null;
};

type CategoryExplorerProps = {
  categories: ExplorerCategory[];
  activeCategory: string;
  totalCount: number;
  lang: Lang;
  onCategory: (id: string) => void;
};

/**
 * Visual category rail with round food thumbnails and item counts.
 * The selected circle stays in view and highlights with a brand ring.
 */
export function CategoryExplorer({
  categories,
  activeCategory,
  totalCount,
  lang,
  onCategory,
}: CategoryExplorerProps) {
  const t = (key: Parameters<typeof translate>[1]) => translate(lang, key);
  const railRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    const rail = railRef.current;
    if (!rail) return;
    const active = rail.querySelector<HTMLElement>('[data-active="true"]');
    active?.scrollIntoView({
      behavior: "smooth",
      block: "nearest",
      inline: "center",
    });
  }, [activeCategory]);

  const entries: ExplorerCategory[] = [
    {
      id: "all",
      name: t("all"),
      name_ne: null,
      count: totalCount,
      image: null,
    },
    ...categories,
  ];

  return (
    <section className="mb-5">
      <div className="mb-3 flex items-baseline justify-between gap-3">
        <h2 className="text-lg font-bold tracking-tight text-stone-900 dark:text-stone-100">
          {t("craving")}
        </h2>
      </div>

      <div
        ref={railRef}
        className="-mx-4 flex snap-x gap-3.5 overflow-x-auto px-4 pb-2 pt-1 [scrollbar-width:none] sm:-mx-0 sm:px-0 [&::-webkit-scrollbar]:hidden"
      >
        {entries.map((category) => {
          const active = activeCategory === category.id;
          const label =
            lang === "ne" && category.name_ne ? category.name_ne : category.name;
          return (
            <button
              key={category.id}
              type="button"
              data-active={active}
              aria-pressed={active}
              onClick={() => onCategory(category.id)}
              className="group flex w-20 shrink-0 snap-start flex-col items-center gap-1.5 text-center sm:w-24"
            >
              <span
                className={`relative flex h-16 w-16 items-center justify-center overflow-hidden rounded-full bg-gradient-to-br from-brand-100 to-brand-50 ring-2 ring-offset-2 ring-offset-stone-50 transition-all duration-200 ease-out group-hover:scale-105 motion-reduce:transform-none sm:h-[4.5rem] sm:w-[4.5rem] dark:from-stone-800 dark:to-stone-700 dark:ring-offset-stone-950 ${
                  active
                    ? "scale-105 ring-brand-500 shadow-lg"
                    : "ring-transparent group-hover:ring-brand-200"
                }`}
              >
                {category.image ? (
                  <img
                    src={category.image}
                    alt=""
                    loading="lazy"
                    className={`h-full w-full object-cover transition-transform duration-200 ease-out ${
                      active ? "scale-110" : "group-hover:scale-110"
                    }`}
                  />
                ) : category.id === "all" ? (
                  <svg
                    viewBox="0 0 24 24"
                    className="h-7 w-7 text-brand-700 dark:text-brand-300"
                    fill="none"
                    aria-hidden="true"
                  >
                    <rect x="4" y="4" width="7" height="7" rx="1.6" stroke="currentColor" strokeWidth="1.7" />
                    <rect x="13" y="4" width="7" height="7" rx="1.6" stroke="currentColor" strokeWidth="1.7" />
                    <rect x="4" y="13" width="7" height="7" rx="1.6" stroke="currentColor" strokeWidth="1.7" />
                    <rect x="13" y="13" width="7" height="7" rx="1.6" stroke="currentColor" strokeWidth="1.7" />
                  </svg>
                ) : (
                  <span className="text-xl font-bold text-brand-700 dark:text-brand-300">
                    {category.name.charAt(0)}
                  </span>
                )}
                <span
                  className={`absolute -bottom-0.5 right-0 min-w-6 rounded-full px-1.5 py-0.5 text-[11px] font-bold shadow-sm ring-2 ring-stone-50 transition-colors dark:ring-stone-950 ${
                    active
                      ? "bg-brand-600 text-white"
                      : "bg-white text-stone-600 ring-stone-50 dark:bg-stone-800 dark:text-stone-200"
                  }`}
                >
                  {category.count}
                </span>
              </span>
              <span
                className={`line-clamp-2 text-xs font-semibold leading-tight transition-colors duration-200 sm:text-sm ${
                  active
                    ? "text-brand-700 dark:text-brand-300"
                    : "text-stone-600 dark:text-stone-300"
                }`}
              >
                {label}
              </span>
            </button>
          );
        })}
      </div>
    </section>
  );
}
