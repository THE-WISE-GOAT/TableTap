import { useCallback, useEffect, useRef, useState } from "react";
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
    <div className="mb-6 space-y-4 rounded-2xl border border-amber-200/80 bg-gradient-to-br from-amber-50 via-white to-white p-4 dark:border-amber-900/50 dark:from-amber-950/30 dark:via-stone-900 dark:to-stone-900 sm:p-5 lg:grid lg:grid-cols-2 lg:gap-5 lg:space-y-0 lg:p-5">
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
  const trackRef = useRef<HTMLUListElement | null>(null);
  const [canScrollLeft, setCanScrollLeft] = useState(false);
  const [canScrollRight, setCanScrollRight] = useState(false);

  const updateArrows = useCallback(() => {
    const track = trackRef.current;
    if (!track) return;
    const maxScroll = track.scrollWidth - track.clientWidth;
    setCanScrollLeft(track.scrollLeft > 4);
    setCanScrollRight(track.scrollLeft < maxScroll - 4);
  }, []);

  useEffect(() => {
    const track = trackRef.current;
    if (!track) return;
    updateArrows();
    const observer = new ResizeObserver(updateArrows);
    observer.observe(track);
    return () => observer.disconnect();
  }, [updateArrows, items.length]);

  function scrollByCard(direction: -1 | 1) {
    const track = trackRef.current;
    if (!track) return;
    const card = track.querySelector<HTMLElement>("li");
    const amount = (card?.offsetWidth ?? 208) + 12;
    track.scrollBy({ left: direction * amount, behavior: "smooth" });
  }

  return (
    <section className="min-w-0">
      <div className="flex items-center justify-between gap-2">
        <h2 className="flex items-center gap-1.5 text-base font-bold text-stone-900 dark:text-stone-100">
          <span className="h-2 w-2 rounded-full bg-amber-500" aria-hidden="true" />
          {t(titleKey)}
        </h2>
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold uppercase tracking-wide text-amber-700 dark:text-amber-300">
            {items.length} {t("items")}
          </span>
          <div className="hidden items-center gap-1 sm:flex">
            <button
              type="button"
              onClick={() => scrollByCard(-1)}
              disabled={!canScrollLeft}
              aria-label={`Previous ${t(titleKey)}`}
              className="flex h-8 w-8 items-center justify-center rounded-full border border-amber-200 bg-white text-amber-800 shadow-sm transition hover:bg-amber-50 disabled:cursor-not-allowed disabled:opacity-35 dark:border-amber-900/60 dark:bg-stone-800 dark:text-amber-200"
            >
              <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" aria-hidden="true">
                <path d="M12 4.5 6.5 10 12 15.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </button>
            <button
              type="button"
              onClick={() => scrollByCard(1)}
              disabled={!canScrollRight}
              aria-label={`Next ${t(titleKey)}`}
              className="flex h-8 w-8 items-center justify-center rounded-full border border-amber-200 bg-white text-amber-800 shadow-sm transition hover:bg-amber-50 disabled:cursor-not-allowed disabled:opacity-35 dark:border-amber-900/60 dark:bg-stone-800 dark:text-amber-200"
            >
              <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" aria-hidden="true">
                <path d="M8 4.5 13.5 10 8 15.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </button>
          </div>
        </div>
      </div>

      <div className="relative mt-3">
        <ul
          ref={trackRef}
          onScroll={updateArrows}
          className="grid snap-x snap-mandatory auto-cols-[calc((100%-0.75rem)/2)] grid-flow-col gap-3 overflow-x-auto scroll-px-1 pb-2 pt-0.5 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
        >
          {items.map((item) => {
            const image = mediaUrl(item.image_url);
            return (
              <li key={item.id} className="min-w-0 snap-start">
                <button
                  type="button"
                  onClick={() => onOpen(item)}
                  className="group/card block w-full overflow-hidden rounded-2xl border border-stone-200 bg-white text-left shadow-sm transition-all duration-200 ease-out hover:-translate-y-1 hover:shadow-md active:scale-[0.99] dark:border-stone-700 dark:bg-stone-800"
                >
                  {image ? (
                    <img
                      src={image}
                      alt=""
                      loading="lazy"
                      className="h-28 w-full object-cover transition-transform duration-200 ease-out group-hover/card:scale-105"
                    />
                  ) : (
                    <div className="flex h-28 w-full items-center justify-center bg-brand-50 text-3xl text-brand-700">
                      {item.name.charAt(0)}
                    </div>
                  )}
                  <div className="p-3">
                    <p className="line-clamp-2 min-h-[2.5rem] text-sm font-semibold leading-snug text-stone-900 dark:text-stone-100">
                      {displayName(item, lang)}
                    </p>
                    <div className="mt-1.5 flex items-center justify-between gap-1">
                      <span className="text-sm font-bold text-brand-700 dark:text-brand-300">
                        {formatNpr(item.base_price_npr)}
                      </span>
                      <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide text-amber-800 dark:bg-amber-900/40 dark:text-amber-200">
                        {t(badgeKey)}
                      </span>
                    </div>
                  </div>
                </button>
              </li>
            );
          })}
        </ul>
        {canScrollLeft ? (
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-0 left-0 w-4 bg-gradient-to-r from-white to-transparent dark:from-stone-900"
          />
        ) : null}
        {canScrollRight ? (
          <div
            aria-hidden="true"
            className="pointer-events-none absolute inset-y-0 right-0 w-6 bg-gradient-to-l from-white to-transparent dark:from-stone-900"
          />
        ) : null}
      </div>
    </section>
  );
}
