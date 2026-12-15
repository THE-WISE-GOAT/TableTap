import { useCallback, useEffect, useRef, useState } from "react";
import type { MenuItem } from "../../../lib/api";
import type { Lang } from "../../../lib/i18n";
import { DishCard } from "./DishCard";

type CuratedRowProps = {
  title: string;
  items: MenuItem[];
  lang: Lang;
  dataSaver: boolean;
  seeAllLabel: string;
  onOpen: (item: MenuItem) => void;
  onSeeAll: () => void;
};

/**
 * A compact horizontal row of dishes inside the curated mixed feed.
 * Cards fill one line, swipe/snap on touch, and the header links to the
 * matching full category or the full menu.
 */
export function CuratedRow({
  title,
  items,
  lang,
  dataSaver,
  seeAllLabel,
  onOpen,
  onSeeAll,
}: CuratedRowProps) {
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
    const amount = (card?.offsetWidth ?? 240) + 12;
    track.scrollBy({ left: direction * amount, behavior: "smooth" });
  }

  if (items.length === 0) return null;

  return (
    <section className="min-w-0">
      <div className="mb-3 flex items-center justify-between gap-2">
        <h2 className="text-lg font-bold tracking-tight text-stone-900 dark:text-stone-100">
          {title}
        </h2>
        <div className="flex shrink-0 items-center gap-1.5">
          <button
            type="button"
            onClick={onSeeAll}
            className="rounded-full px-2.5 py-1 text-sm font-semibold text-brand-700 transition hover:bg-brand-50 dark:text-brand-300 dark:hover:bg-brand-900/30"
          >
            {seeAllLabel} →
          </button>
          <div className="hidden items-center gap-1 sm:flex">
            <button
              type="button"
              onClick={() => scrollByCard(-1)}
              disabled={!canScrollLeft}
              aria-label={`Previous ${title}`}
              className="flex h-8 w-8 items-center justify-center rounded-full border border-stone-200 bg-white text-stone-700 shadow-sm transition hover:bg-stone-50 disabled:cursor-not-allowed disabled:opacity-35 dark:border-stone-700 dark:bg-stone-800 dark:text-stone-200"
            >
              <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" aria-hidden="true">
                <path d="M12 4.5 6.5 10 12 15.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </button>
            <button
              type="button"
              onClick={() => scrollByCard(1)}
              disabled={!canScrollRight}
              aria-label={`Next ${title}`}
              className="flex h-8 w-8 items-center justify-center rounded-full border border-stone-200 bg-white text-stone-700 shadow-sm transition hover:bg-stone-50 disabled:cursor-not-allowed disabled:opacity-35 dark:border-stone-700 dark:bg-stone-800 dark:text-stone-200"
            >
              <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" aria-hidden="true">
                <path d="M8 4.5 13.5 10 8 15.5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </button>
          </div>
        </div>
      </div>

      <ul
        ref={trackRef}
        onScroll={updateArrows}
        className="flex snap-x gap-3 overflow-x-auto scroll-px-1 pb-2 pt-0.5 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden [&>li]:w-[15.5rem] [&>li]:shrink-0 [&>li]:snap-start sm:[&>li]:w-[17rem]"
      >
        {items.map((item) => (
          <DishCard
            key={item.id}
            item={item}
            lang={lang}
            dataSaver={dataSaver}
            onOpen={() => onOpen(item)}
          />
        ))}
      </ul>
    </section>
  );
}
