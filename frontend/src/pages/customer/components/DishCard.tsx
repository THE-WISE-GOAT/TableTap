import { mediaUrl, type MenuItem } from "../../../lib/api";
import { formatNpr } from "../../../lib/money";
import { translate, type Lang } from "../../../lib/i18n";
import { DIET_FILTERS, displayDescription, displayName } from "../filters";
import { AllergenWarning, DietBadges } from "./Badges";

type DishCardProps = {
  item: MenuItem;
  lang: Lang;
  dataSaver: boolean;
  onOpen: () => void;
};

export function DishCard({ item, lang, dataSaver, onOpen }: DishCardProps) {
  const name = displayName(item, lang);
  const description = displayDescription(item, lang);
  const t = (key: Parameters<typeof translate>[1]) => translate(lang, key);
  const imageSrc = mediaUrl(item.image_url);
  const hasImage = Boolean(imageSrc) && !dataSaver;

  return (
    <li>
      <button
        type="button"
        onClick={onOpen}
        disabled={!item.is_available}
        className="flex w-full gap-3 rounded-2xl border border-stone-200/80 bg-white p-3 text-left shadow-card transition hover:border-brand-200 active:scale-[0.995] disabled:opacity-60 dark:border-stone-800 dark:bg-stone-900"
      >
        {hasImage ? (
          <img
            src={imageSrc ?? ""}
            alt=""
            loading="lazy"
            decoding="async"
            className="h-24 w-24 shrink-0 rounded-xl object-cover ring-1 ring-inset ring-stone-900/5"
          />
        ) : null}

        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-2">
            <h3 className="text-sm font-semibold leading-snug text-stone-900 dark:text-stone-100">
              {name}
            </h3>
            <span className="whitespace-nowrap rounded-md bg-stone-50 px-1.5 py-0.5 text-sm font-bold text-brand-700 ring-1 ring-inset ring-stone-200/70 dark:bg-stone-800 dark:ring-stone-700">
              {formatNpr(item.base_price_npr)}
            </span>
          </div>

          {description ? (
            <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-stone-500 dark:text-stone-400">
              {description}
            </p>
          ) : null}

          <div className="mt-2 space-y-1.5">
            <DietBadges tags={item.dietary_tags} lang={lang} max={3} />
            <AllergenWarning
              allergens={item.allergen_warnings}
              label={t("contains")}
              compact
            />
          </div>

          <div className="mt-2 flex items-center justify-between gap-2">
            {!item.is_available ? (
              <span className="rounded-full bg-stone-100 px-2 py-0.5 text-[11px] font-semibold uppercase tracking-wide text-stone-500 dark:bg-stone-800 dark:text-stone-400">
                {t("soldOut")}
              </span>
            ) : (
              <span className="inline-flex min-w-0 items-center gap-1 text-[12px] text-stone-400">
                {item.modifier_groups.length > 0 ? (
                  <>
                    <svg viewBox="0 0 16 16" className="h-3 w-3 shrink-0" fill="none" aria-hidden="true">
                      <path d="M3 5h10M3 8h10M3 11h6" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
                    </svg>
                    <span className="truncate">{t("customize")}</span>
                  </>
                ) : null}
              </span>
            )}
            <span
              aria-hidden="true"
              className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-600 text-base font-semibold leading-none text-white shadow-sm"
            >
              +
            </span>
          </div>
        </div>
      </button>
    </li>
  );
}

/** Pills stay visible even when a category has no match, so filters are discoverable. */
export function FilterSummary({ active }: { active: string[] }) {
  if (active.length === 0) return null;
  const labels = DIET_FILTERS.filter((f) => active.includes(f.id)).map((f) => f.id);
  return <span className="sr-only">{labels.join(", ")}</span>;
}
