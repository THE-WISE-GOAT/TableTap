import { mediaUrl, type MenuItem } from "../../../lib/api";
import { translate, type Lang } from "../../../lib/i18n";
import { formatNpr } from "../../../lib/money";
import { displayName } from "../filters";

type DealsStripProps = {
  combos: MenuItem[];
  specials: MenuItem[];
  lang: Lang;
  onOpen: (item: MenuItem) => void;
};

/**
 * Deals near the top of the menu.
 *
 * Combo dishes (a food + drink or add-on bundle) and today's specials are
 * pulled from the restaurant's own catalog, so every starter pack shows its
 * real offers without a second data source. If a pack has neither, the strip
 * stays out of the way.
 */
export function DealsStrip({ combos, specials, lang, onOpen }: DealsStripProps) {
  if (combos.length === 0 && specials.length === 0) return null;

  return (
    <div className="mb-5 space-y-3 rounded-2xl border border-amber-200/80 bg-gradient-to-br from-amber-50 via-white to-white p-3 dark:border-amber-900/50 dark:from-amber-950/30 dark:via-stone-900 dark:to-stone-900 lg:grid lg:grid-cols-2 lg:gap-4 lg:space-y-0 lg:p-4">
      {combos.length > 0 ? (
        <DealRow
          titleKey="comboOffers"
          badgeKey="comboBadge"
          items={combos}
          lang={lang}
          onOpen={onOpen}
        />
      ) : null}
      {specials.length > 0 ? (
        <DealRow
          titleKey="todaysSpecial"
          badgeKey="specialBadge"
          items={specials}
          lang={lang}
          onOpen={onOpen}
        />
      ) : null}
    </div>
  );
}

function DealRow({
  titleKey,
  badgeKey,
  items,
  lang,
  onOpen,
}: {
  titleKey: "comboOffers" | "todaysSpecial";
  badgeKey: "comboBadge" | "specialBadge";
  items: MenuItem[];
  lang: Lang;
  onOpen: (item: MenuItem) => void;
}) {
  const t = (key: Parameters<typeof translate>[1]) => translate(lang, key);

  return (
    <section>
      <div className="flex items-baseline justify-between gap-2">
        <h2 className="flex items-center gap-1.5 text-sm font-bold text-stone-900 dark:text-stone-100">
          <span className="h-2 w-2 rounded-full bg-amber-500" aria-hidden="true" />
          {t(titleKey)}
        </h2>
        <span className="text-[11px] font-semibold uppercase tracking-wide text-amber-700 dark:text-amber-300">
          {items.length} {t("items")}
        </span>
      </div>

      <ul className="-mx-1 mt-2 flex snap-x gap-2 overflow-x-auto px-1 pb-1 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
        {items.map((item) => {
          const image = mediaUrl(item.image_url);
          return (
            <li key={item.id} className="w-40 shrink-0 snap-start sm:w-48">
              <button
                type="button"
                onClick={() => onOpen(item)}
                className="block w-full overflow-hidden rounded-xl border border-stone-200 bg-white text-left shadow-sm transition active:scale-[0.99] dark:border-stone-700 dark:bg-stone-800"
              >
                {image ? (
                  <img
                    src={image}
                    alt=""
                    loading="lazy"
                    className="h-24 w-full object-cover"
                  />
                ) : (
                  <div className="flex h-24 w-full items-center justify-center bg-brand-50 text-2xl text-brand-700">
                    {item.name.charAt(0)}
                  </div>
                )}
                <div className="p-2">
                  <p className="line-clamp-2 min-h-[2.1rem] text-xs font-semibold leading-snug text-stone-900 dark:text-stone-100">
                    {displayName(item, lang)}
                  </p>
                  <div className="mt-1 flex items-center justify-between gap-1">
                    <span className="text-xs font-bold text-brand-700 dark:text-brand-300">
                      {formatNpr(item.base_price_npr)}
                    </span>
                    <span className="rounded-full bg-amber-100 px-1.5 py-0.5 text-[10px] font-bold uppercase tracking-wide text-amber-800 dark:bg-amber-900/40 dark:text-amber-200">
                      {t(badgeKey)}
                    </span>
                  </div>
                </div>
              </button>
            </li>
          );
        })}
      </ul>
    </section>
  );
}
