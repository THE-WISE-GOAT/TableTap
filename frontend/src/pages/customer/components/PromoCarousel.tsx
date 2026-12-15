import { useEffect, useMemo, useRef, useState } from "react";
import { mediaUrl, type MenuItem } from "../../../lib/api";
import { translate, type Lang, type StringKey } from "../../../lib/i18n";
import { formatNpr } from "../../../lib/money";
import { displayDescription, displayName } from "../filters";

type PromoCarouselProps = {
  combos: MenuItem[];
  specials: MenuItem[];
  lang: Lang;
  onOpen: (item: MenuItem) => void;
};

type PromoSlide =
  | {
      kind: "item";
      id: string;
      item: MenuItem;
      kickerKey: StringKey;
      image: string | null;
    }
  | {
      kind: "perk";
      id: string;
      titleKey: StringKey;
      textKey: StringKey;
      emoji: string;
    };

const AUTO_ADVANCE_MS = 5200;

/**
 * Wide promotional banner carousel under the restaurant header.
 *
 * Real combo/special dishes lead the slides (using their own photos), followed
 * by one ordering-perk slide. It auto-advances, pauses on hover/touch, and
 * supports swipe, dots and arrow controls.
 */
export function PromoCarousel({ combos, specials, lang, onOpen }: PromoCarouselProps) {
  const t = (key: StringKey) => translate(lang, key);
  const [index, setIndex] = useState(0);
  const [paused, setPaused] = useState(false);
  const touchStart = useRef<number | null>(null);

  const slides = useMemo<PromoSlide[]>(() => {
    const featured: PromoSlide[] = [
      ...combos.slice(0, 2).map<PromoSlide>((item) => ({
        kind: "item",
        id: `combo-${item.id}`,
        item,
        kickerKey: "comboBadge",
        image: mediaUrl(item.image_url),
      })),
      ...specials.slice(0, 2).map<PromoSlide>((item) => ({
        kind: "item",
        id: `special-${item.id}`,
        item,
        kickerKey: "specialBadge",
        image: mediaUrl(item.image_url),
      })),
    ].slice(0, 3);

    const perks: PromoSlide[] = [
      { kind: "perk", id: "perk-order", titleKey: "promoOrderTitle", textKey: "promoOrderText", emoji: "🍽️" },
      { kind: "perk", id: "perk-pay", titleKey: "promoPayTitle", textKey: "promoPayText", emoji: "💳" },
    ];

    // Always show at least one deal plus a perk when deals exist; otherwise the
    // ordering perks carry the banner on their own.
    return [...featured, ...perks].slice(0, 4);
  }, [combos, specials]);

  const count = slides.length;
  const current = Math.min(index, count - 1);

  useEffect(() => {
    if (count <= 1 || paused) return;
    if (window.matchMedia?.("(prefers-reduced-motion: reduce)").matches) return;
    const timer = window.setInterval(
      () => setIndex((value) => (value + 1) % count),
      AUTO_ADVANCE_MS,
    );
    return () => window.clearInterval(timer);
  }, [count, paused]);

  function go(to: number) {
    setIndex(((to % count) + count) % count);
  }

  return (
    <section
      aria-roledescription="carousel"
      aria-label={t("promotions")}
      className="group/carousel relative overflow-hidden rounded-3xl bg-stone-950 shadow-card ring-1 ring-stone-900/10 dark:ring-stone-700"
      onMouseEnter={() => setPaused(true)}
      onMouseLeave={() => setPaused(false)}
      onFocus={() => setPaused(true)}
      onBlur={() => setPaused(false)}
      onTouchStart={(event) => {
        setPaused(true);
        touchStart.current = event.touches[0]?.clientX ?? null;
      }}
      onTouchEnd={(event) => {
        const start = touchStart.current;
        touchStart.current = null;
        if (start === null) return;
        const delta = (event.changedTouches[0]?.clientX ?? start) - start;
        if (Math.abs(delta) > 40) go(current + (delta < 0 ? 1 : -1));
        window.setTimeout(() => setPaused(false), 1200);
      }}
    >
      <div
        className="flex transition-transform duration-500 ease-out"
        style={{ transform: `translateX(-${current * 100}%)` }}
      >
        {slides.map((slide, slideIndex) => (
          <div
            key={slide.id}
            aria-hidden={slideIndex !== current}
            className="w-full shrink-0"
          >
            {slide.kind === "item" ? (
              <button
                type="button"
                tabIndex={slideIndex === current ? 0 : -1}
                onClick={() => onOpen(slide.item)}
                className="relative block h-44 w-full overflow-hidden text-left sm:h-52 lg:h-56"
              >
                {slide.image ? (
                  <img
                    src={slide.image}
                    alt=""
                    loading={slideIndex === 0 ? "eager" : "lazy"}
                    className="absolute inset-0 h-full w-full object-cover transition-transform duration-300 ease-out hover:scale-105"
                  />
                ) : (
                  <div className="absolute inset-0 bg-gradient-to-br from-brand-700 via-brand-800 to-stone-950" />
                )}
                <div className="absolute inset-0 bg-gradient-to-r from-stone-950/90 via-stone-950/65 to-stone-950/10" />
                <div className="relative flex h-full flex-col justify-between p-5 sm:p-6">
                  <span className="inline-flex w-fit items-center gap-1.5 rounded-full bg-amber-400 px-3 py-1 text-xs font-bold uppercase tracking-wide text-stone-950 shadow-sm">
                    {t(slide.kickerKey)}
                  </span>
                  <div>
                    <p className="line-clamp-1 text-xl font-black leading-tight text-white sm:text-2xl lg:text-3xl">
                      {displayName(slide.item, lang)}
                    </p>
                    {displayDescription(slide.item, lang) ? (
                      <p className="mt-1 line-clamp-1 max-w-lg text-sm text-white/80">
                        {displayDescription(slide.item, lang)}
                      </p>
                    ) : null}
                    <div className="mt-2.5 flex items-center gap-2">
                      <span className="rounded-full bg-white px-3 py-1 text-sm font-bold text-brand-700 shadow-sm">
                        {formatNpr(slide.item.base_price_npr)}
                      </span>
                      <span className="inline-flex items-center gap-1 rounded-full bg-white/15 px-3 py-1 text-sm font-semibold text-white ring-1 ring-inset ring-white/25">
                        {t("viewOrder")} →
                      </span>
                    </div>
                  </div>
                </div>
              </button>
            ) : (
              <div className="relative flex h-44 w-full items-center overflow-hidden bg-gradient-to-br from-brand-700 via-brand-800 to-stone-950 sm:h-52 lg:h-56">
                <div
                  aria-hidden="true"
                  className="pointer-events-none absolute -right-10 -top-16 h-56 w-56 rounded-full bg-accent-500/30 blur-3xl"
                />
                <div className="relative flex items-center gap-4 p-5 sm:p-7">
                  <span className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-white/10 text-3xl ring-1 ring-inset ring-white/20 sm:h-16 sm:w-16">
                    {slide.emoji}
                  </span>
                  <div className="min-w-0">
                    <p className="text-xl font-black leading-tight text-white sm:text-2xl lg:text-3xl">
                      {t(slide.titleKey)}
                    </p>
                    <p className="mt-1.5 max-w-lg text-sm text-white/80 sm:text-base">
                      {t(slide.textKey)}
                    </p>
                  </div>
                </div>
              </div>
            )}
          </div>
        ))}
      </div>

      {count > 1 ? (
        <>
          <button
            type="button"
            onClick={() => go(current - 1)}
            aria-label={t("previousSlide")}
            className="absolute left-2.5 top-1/2 hidden h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full bg-stone-950/50 text-white backdrop-blur-sm transition hover:bg-stone-950/80 sm:flex"
          >
            <svg viewBox="0 0 20 20" className="h-5 w-5" fill="none" aria-hidden="true">
              <path d="M12.5 4.5 7 10l5.5 5.5" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
          <button
            type="button"
            onClick={() => go(current + 1)}
            aria-label={t("nextSlide")}
            className="absolute right-2.5 top-1/2 hidden h-10 w-10 -translate-y-1/2 items-center justify-center rounded-full bg-stone-950/50 text-white backdrop-blur-sm transition hover:bg-stone-950/80 sm:flex"
          >
            <svg viewBox="0 0 20 20" className="h-5 w-5" fill="none" aria-hidden="true">
              <path d="M7.5 4.5 13 10l-5.5 5.5" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>

          <div className="absolute inset-x-0 bottom-3 flex items-center justify-center gap-1.5">
            {slides.map((slide, slideIndex) => (
              <button
                key={slide.id}
                type="button"
                onClick={() => go(slideIndex)}
                aria-label={`${t("promotions")} ${slideIndex + 1}`}
                aria-current={slideIndex === current}
                className={`h-2 rounded-full transition-all duration-300 ${
                  slideIndex === current
                    ? "w-6 bg-white"
                    : "w-2 bg-white/50 hover:bg-white/75"
                }`}
              />
            ))}
          </div>
        </>
      ) : null}
    </section>
  );
}
