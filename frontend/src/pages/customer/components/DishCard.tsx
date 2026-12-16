import { mediaUrl, type MenuItem } from "../../../lib/api";
import { formatNpr, nprToPaisa } from "../../../lib/money";
import { translate, type Lang } from "../../../lib/i18n";
import { useCartStore } from "../../../store/cart";
import { DIET_FILTERS, displayDescription, displayName } from "../filters";
import { AllergenWarning, DietBadges, VegMark } from "./Badges";

type DishCardProps = {
  item: MenuItem;
  lang: Lang;
  dataSaver: boolean;
  onOpen: () => void;
};

/** Key used for a plain dish added straight from the card (no modifiers). */
function simpleLineKey(itemId: string): string {
  return `${itemId}|||`;
}

export function DishCard({ item, lang, dataSaver, onOpen }: DishCardProps) {
  const name = displayName(item, lang);
  const description = displayDescription(item, lang);
  const t = (key: Parameters<typeof translate>[1]) => translate(lang, key);
  const imageSrc = mediaUrl(item.image_url);
  const hasImage = Boolean(imageSrc) && !dataSaver;

  const add = useCartStore((state) => state.add);
  const setQuantity = useCartStore((state) => state.setQuantity);
  const lineKey = simpleLineKey(item.id);
  const quantity = useCartStore(
    (state) => state.lines.find((line) => line.key === lineKey)?.quantity ?? 0,
  );

  const configurable = item.modifier_groups.length > 0;
  const spicy =
    item.dietary_tags.includes("SPICY") ||
    item.modifier_groups.some((group) => /spice/i.test(group.name));
  // Veg / non-veg and spicy already have their own marks on the photo, so the
  // badge row only carries the extra diet claims that add information.
  const extraDietTags = item.dietary_tags.filter(
    (tag) => !["SPICY", "NON_VEG", "VEGETARIAN"].includes(tag),
  );

  function addPlain() {
    if (!item.is_available) return;
    add({
      key: lineKey,
      menuItemId: item.id,
      name: item.name,
      nameNe: item.name_ne,
      quantity: 1,
      unitPaisa: nprToPaisa(item.base_price_npr),
      optionIds: [],
      optionLabels: [],
      spice: null,
      notes: null,
      dietaryTags: item.dietary_tags,
    });
  }

  return (
    <li className="group h-full">
      <article className="flex h-full flex-col overflow-hidden rounded-2xl border border-stone-200/80 bg-white shadow-card transition-all duration-200 ease-out hover:-translate-y-1 hover:border-brand-200 hover:shadow-lg motion-reduce:transform-none motion-reduce:transition-none dark:border-stone-800 dark:bg-stone-900 dark:hover:border-brand-800">
        <button
          type="button"
          onClick={onOpen}
          disabled={!item.is_available}
          aria-label={name}
          className="relative block h-36 w-full shrink-0 overflow-hidden text-left disabled:cursor-not-allowed sm:h-40"
        >
          {hasImage ? (
            <img
              src={imageSrc ?? ""}
              alt=""
              loading="lazy"
              decoding="async"
              className="h-full w-full object-cover transition-transform duration-200 ease-out group-hover:scale-105 motion-reduce:transform-none"
            />
          ) : (
            <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-brand-100 via-brand-50 to-stone-100 text-4xl font-black text-brand-700 dark:from-brand-900/40 dark:via-stone-800 dark:to-stone-900 dark:text-brand-300">
              {item.name.charAt(0)}
            </div>
          )}
          <div
            aria-hidden="true"
            className="absolute inset-x-0 bottom-0 h-16 bg-gradient-to-t from-stone-950/45 to-transparent"
          />
          <div className="absolute left-2.5 top-2.5 flex items-center gap-1.5">
            <VegMark
              tags={item.dietary_tags}
              label={item.dietary_tags.includes("NON_VEG") ? t("nonVeg") : t("veg")}
            />
            {spicy ? (
              <span className="inline-flex items-center gap-1 rounded-full bg-orange-600/90 px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide text-white shadow-sm backdrop-blur-sm">
                <svg viewBox="0 0 20 20" className="h-3 w-3" fill="currentColor" aria-hidden="true">
                  <path d="M10.8 2c.3 2.6-1 4-2.4 5.4C7 8.8 6 10 6 12.2A4.8 4.8 0 0 0 10.8 17a4.8 4.8 0 0 0 4.8-4.8c0-2.6-1.4-4.2-2.4-5.5-.3 1.2-.9 2-1.8 2.4.2-2.6 0-5-.6-7.1Z" />
                </svg>
                {t("spicy")}
              </span>
            ) : null}
          </div>
          {!item.is_available ? (
            <span className="absolute inset-x-0 bottom-0 bg-stone-950/70 px-3 py-1.5 text-center text-xs font-bold uppercase tracking-wide text-white">
              {t("soldOut")}
            </span>
          ) : null}
        </button>

        <div className="flex flex-1 flex-col p-3.5 sm:p-4">
          <div className="flex items-start justify-between gap-2.5">
            <h3 className="line-clamp-2 min-w-0 text-base font-bold leading-snug text-stone-900 dark:text-stone-100">
              {name}
            </h3>
            <span className="shrink-0 whitespace-nowrap text-base font-extrabold leading-snug text-brand-700 dark:text-brand-300">
              {formatNpr(item.base_price_npr)}
            </span>
          </div>

          {description ? (
            <p className="mt-1 line-clamp-2 text-sm leading-snug text-stone-500 dark:text-stone-400">
              {description}
            </p>
          ) : null}

          {extraDietTags.length > 0 || item.allergen_warnings.length > 0 ? (
            <div className="mt-2.5 flex flex-wrap items-center gap-1.5">
              <DietBadges tags={extraDietTags} lang={lang} max={2} />
              <AllergenWarning
                allergens={item.allergen_warnings}
                label={t("contains")}
                compact
              />
            </div>
          ) : null}

          <div className="mt-auto flex items-center justify-between gap-2 pt-3">
            {!item.is_available ? (
              <span className="rounded-full bg-stone-100 px-2.5 py-1 text-xs font-semibold uppercase tracking-wide text-stone-500 dark:bg-stone-800 dark:text-stone-400">
                {t("soldOut")}
              </span>
            ) : configurable ? (
              <span className="inline-flex min-w-0 items-center gap-1 truncate text-sm text-stone-400">
                <svg viewBox="0 0 16 16" className="h-4 w-4 shrink-0" fill="none" aria-hidden="true">
                  <path d="M3 5h10M3 8h10M3 11h6" stroke="currentColor" strokeWidth="1.3" strokeLinecap="round" />
                </svg>
                <span className="truncate">{t("customize")}</span>
              </span>
            ) : (
              <span className="text-xs text-stone-400">
                {quantity > 0 ? `${quantity} × ${formatNpr(item.base_price_npr)}` : ""}
              </span>
            )}

            {!item.is_available ? (
              <span aria-hidden="true" className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-stone-200 text-lg font-semibold leading-none text-stone-400">
                +
              </span>
            ) : configurable ? (
              <button
                type="button"
                onClick={onOpen}
                className="inline-flex h-10 items-center gap-1.5 rounded-full bg-brand-600 px-4 text-sm font-bold text-white shadow-sm transition duration-150 hover:bg-brand-700 active:scale-95"
              >
                {t("customize")}
                <span aria-hidden="true" className="text-base leading-none">+</span>
              </button>
            ) : quantity > 0 ? (
              <div className="animate-pop inline-flex items-center rounded-full bg-brand-600 text-white shadow-sm ring-1 ring-brand-700/20">
                <button
                  type="button"
                  onClick={() => setQuantity(lineKey, quantity - 1)}
                  aria-label={`${t("quantity")} −`}
                  className="flex h-10 w-10 items-center justify-center rounded-l-full text-xl font-semibold leading-none transition hover:bg-brand-700 active:scale-90"
                >
                  −
                </button>
                <span className="min-w-8 text-center text-base font-bold" aria-live="polite">
                  {quantity}
                </span>
                <button
                  type="button"
                  onClick={() => setQuantity(lineKey, quantity + 1)}
                  aria-label={`${t("quantity")} +`}
                  className="flex h-10 w-10 items-center justify-center rounded-r-full text-xl font-semibold leading-none transition hover:bg-brand-700 active:scale-90"
                >
                  +
                </button>
              </div>
            ) : (
              <button
                type="button"
                onClick={addPlain}
                className="inline-flex h-10 items-center gap-1.5 rounded-full bg-brand-600 px-4 text-sm font-bold text-white shadow-sm transition duration-150 hover:bg-brand-700 hover:shadow-md active:scale-95"
              >
                {t("addPlus")}
              </button>
            )}
          </div>
        </div>
      </article>
    </li>
  );
}

/** Pills stay visible even when a category has no match, so filters are discoverable. */
export function FilterSummary({ active }: { active: string[] }) {
  if (active.length === 0) return null;
  const labels = DIET_FILTERS.filter((f) => active.includes(f.id)).map((f) => f.id);
  return <span className="sr-only">{labels.join(", ")}</span>;
}
