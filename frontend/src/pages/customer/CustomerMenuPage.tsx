import { useEffect, useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { ThemeToggle } from "../../components/ui/ThemeToggle";
import { mediaUrl, type MenuItem } from "../../lib/api";
import { applyBranding, monogram } from "../../lib/branding";
import { formatPaisa } from "../../lib/money";
import { translate, type Lang, type StringKey } from "../../lib/i18n";
import { menuCacheKey, useMenuStore } from "../../store/menu";
import { usePreferences } from "../../store/preferences";
import {
  cartCount,
  cartTotalPaisa,
  useCartStore,
} from "../../store/cart";
import { sessionMatches, useSessionStore } from "../../store/session";
import { useOutboxStore } from "../../store/outbox";
import { CartDrawer } from "./components/CartDrawer";
import { DealsStrip } from "./components/DealsStrip";
import { DishCard } from "./components/DishCard";
import { DishDrawer } from "./components/DishDrawer";
import { FilterBar } from "./components/FilterBar";
import { FilterDrawer } from "./components/FilterDrawer";
import { RetryBanner } from "./components/RetryBanner";
import { SessionDrawer } from "./components/SessionDrawer";
import { TakeawayStatusBanner } from "./components/TakeawayStatusBanner";
import {
  ALLERGEN_ORDER,
  matchesAllergens,
  matchesDiet,
  matchesSearch,
  type DietFilterId,
} from "./filters";
import { useOnlineStatus } from "./useOnlineStatus";

type CustomerMenuPageProps = {
  mode: "dine_in" | "takeaway";
  /** Set on a tenant subdomain, where the host already names the restaurant. */
  slug?: string;
};

export function CustomerMenuPage({ mode, slug: slugProp }: CustomerMenuPageProps) {
  const params = useParams();
  const slug = slugProp ?? params.slug ?? "";
  const tableCode = params.tableCode;
  const [searchParams] = useSearchParams();
  const tableToken = searchParams.get("k");

  const {
    menu: loadedMenu,
    status: menuStatus,
    error: menuError,
    fromCache: menuFromCache,
    cachedAt: menuCachedAt,
    requestKey: menuRequestKey,
    blocked,
    load,
  } = useMenuStore();
  const lang = usePreferences((state) => state.lang);
  const dataSaver = usePreferences((state) => state.dataSaver);
  const setLang = usePreferences((state) => state.setLang);
  const toggleDataSaver = usePreferences((state) => state.toggleDataSaver);

  const lines = useCartStore((state) => state.lines);
  const ensureContext = useCartStore((state) => state.ensureContext);
  const addLine = useCartStore((state) => state.add);

  const storedSession = useSessionStore((state) => state.active);
  const clearSession = useSessionStore((state) => state.clear);
  const refreshOutbox = useOutboxStore((state) => state.refresh);
  const flushOutbox = useOutboxStore((state) => state.flush);

  const online = useOnlineStatus();

  const [query, setQuery] = useState("");
  const [filters, setFilters] = useState<DietFilterId[]>([]);
  const [avoidAllergens, setAvoidAllergens] = useState<string[]>([]);
  const [activeCategory, setActiveCategory] = useState("all");
  const [filtersOpen, setFiltersOpen] = useState(false);
  const [selected, setSelected] = useState<MenuItem | null>(null);
  const [cartOpen, setCartOpen] = useState(false);
  const [sessionOpen, setSessionOpen] = useState(false);

  const t = (key: StringKey) => translate(lang, key);
  const protocol = mode === "dine_in" ? "dine_in" : "takeaway";
  const canLoad = mode === "takeaway" || Boolean(tableToken);
  const contextKey = menuCacheKey(slug, mode, tableToken);

  // Only a menu fetched for this exact route may render. load() clears the
  // store when the context changes, but this also covers the render that
  // happens before its effect runs.
  const menuIsCurrent = menuRequestKey === contextKey;
  const menu = menuIsCurrent ? loadedMenu : null;

  // The tenant's saved colours re-skin every brand utility in the app.
  useEffect(() => {
    if (!menu?.restaurant) return;
    applyBranding(menu.restaurant);
  }, [
    menu?.restaurant.primary_color,
    menu?.restaurant.accent_color,
    menu?.restaurant,
  ]);
  const status = menuIsCurrent ? menuStatus : "loading";
  const error = menuIsCurrent ? menuError : null;
  const fromCache = menuIsCurrent && menuFromCache;
  const cachedAt = menuIsCurrent ? menuCachedAt : null;

  // A session belongs to one restaurant/table. Ignore anything else so a
  // shared phone never shows a previous diner's order or bill controls.
  const active = sessionMatches(storedSession, {
    slug,
    mode: protocol,
    tableToken,
  })
    ? storedSession
    : null;

  useEffect(() => {
    ensureContext(contextKey);
  }, [contextKey, ensureContext]);

  useEffect(() => {
    if (!canLoad) return;
    void load(slug, { mode: protocol, tableToken });
  }, [canLoad, load, protocol, slug, tableToken]);

  // Restore this visit's outbox from IndexedDB, then drain only the orders
  // queued for this exact restaurant, mode and table: an order left over from
  // another diner or menu must never be submitted from here.
  useEffect(() => {
    if (!canLoad) return;
    void (async () => {
      await refreshOutbox();
      if (online) {
        await flushOutbox({ slug, mode: protocol, tableToken });
      }
    })();
  }, [canLoad, refreshOutbox, flushOutbox, online, slug, protocol, tableToken]);

  // Drop a session left behind by another diner or table rather than keeping
  // it around for a later visit to resume.
  useEffect(() => {
    if (!canLoad || !storedSession) return;
    if (
      sessionMatches(storedSession, { slug, mode: protocol, tableToken })
    ) {
      return;
    }
    // Handover on a shared phone: the old diner's unsent items must not be
    // shown to, or submitted by, the next diner.
    useCartStore.getState().clear();
    clearSession();
  }, [canLoad, storedSession, clearSession, slug, protocol, tableToken]);

  const matchesActiveFilters = useMemo(
    () => (item: MenuItem) =>
      matchesDiet(item, filters) &&
      matchesAllergens(item, avoidAllergens) &&
      matchesSearch(item, query, lang),
    [filters, avoidAllergens, query, lang],
  );

  const categories = useMemo(
    () =>
      (menu?.categories ?? [])
        .filter((category) => activeCategory === "all" || category.id === activeCategory)
        .map((category) => ({
          ...category,
          items: category.items.filter(matchesActiveFilters),
        }))
        .filter((category) => category.items.length > 0),
    [menu, matchesActiveFilters, activeCategory],
  );

  // Counts ignore the selected category so every pill shows how many dishes it
  // holds under the current search and filters.
  const categoryOptions = useMemo(
    () =>
      (menu?.categories ?? []).map((category) => ({
        id: category.id,
        name: category.name,
        name_ne: category.name_ne,
        count: category.items.filter(matchesActiveFilters).length,
      })),
    [menu, matchesActiveFilters],
  );

  const allergenOptions = useMemo(() => {
    const found = new Set<string>();
    for (const category of menu?.categories ?? []) {
      for (const item of category.items) {
        for (const warning of item.allergen_warnings) {
          const value = warning.trim().toLowerCase();
          if (value) found.add(value);
        }
      }
    }
    return [...found].sort((a, b) => {
      const left = ALLERGEN_ORDER.indexOf(a);
      const right = ALLERGEN_ORDER.indexOf(b);
      return (
        (left === -1 ? ALLERGEN_ORDER.length : left) -
          (right === -1 ? ALLERGEN_ORDER.length : right) || a.localeCompare(b)
      );
    });
  }, [menu]);

  // Deals come from the restaurant's own catalog: any dish or section named a
  // combo/offer, and anything marked a special or "today".
  const deals = useMemo(() => {
    const combos: MenuItem[] = [];
    const specials: MenuItem[] = [];
    const seen = new Set<string>();
    for (const category of menu?.categories ?? []) {
      const comboCategory = /combo|offer|deal/i.test(category.name);
      const specialCategory = /special|today/i.test(category.name);
      for (const item of category.items) {
        if (!item.is_available) continue;
        if (
          (comboCategory || /combo|offer|deal/i.test(item.name)) &&
          !seen.has(item.id)
        ) {
          combos.push(item);
          seen.add(item.id);
        } else if (
          (specialCategory || /special|today/i.test(item.name)) &&
          !seen.has(item.id)
        ) {
          specials.push(item);
          seen.add(item.id);
        }
      }
    }
    return { combos: combos.slice(0, 12), specials: specials.slice(0, 12) };
  }, [menu]);

  // One existing dish photo doubles as the hero backdrop: no extra asset,
  // and the browser reuses the image it already cached for the menu.
  const heroImage = useMemo(() => {
    if (dataSaver) return null;
    const candidates = [
      ...deals.combos,
      ...deals.specials,
      ...(menu?.categories.flatMap((category) => category.items) ?? []),
    ];
    const pick = candidates.find((item) => item.image_url);
    return mediaUrl(pick?.image_url ?? null);
  }, [dataSaver, deals, menu]);

  useEffect(() => {
    if (!menu || activeCategory === "all") return;
    if (!menu.categories.some((category) => category.id === activeCategory)) {
      setActiveCategory("all");
    }
  }, [menu, activeCategory]);

  const resultCount = categories.reduce((sum, category) => sum + category.items.length, 0);
  const filterCount = filters.length + avoidAllergens.length;
  const showDeals =
    status === "ready" &&
    !query.trim() &&
    filterCount === 0 &&
    activeCategory === "all";

  if (!canLoad) return <ScanPrompt slug={slug} />;

  // The tenant was suspended, expired, or lapsed mid-order: this diner sees a
  // calm explanation rather than a generic menu error.
  if (blocked) return <SubscriptionPaused kind={blocked} />;

  const heading =
    mode === "takeaway"
      ? t("takeaway")
      : (menu?.table?.label ?? `${t("table")} ${tableCode ?? ""}`);

  function toggleFilter(id: DietFilterId) {
    setFilters((current) =>
      current.includes(id) ? current.filter((value) => value !== id) : [...current, id],
    );
  }

  function toggleAllergen(allergen: string) {
    setAvoidAllergens((current) =>
      current.includes(allergen)
        ? current.filter((value) => value !== allergen)
        : [...current, allergen],
    );
  }

  function clearTagFilters() {
    setFilters([]);
    setAvoidAllergens([]);
  }

  function resetMenuFilters() {
    clearTagFilters();
    setQuery("");
    setActiveCategory("all");
  }

  function selectCategory(id: string) {
    setActiveCategory(id);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  return (
    <main className="relative min-h-dvh bg-stone-50 pb-32 dark:bg-stone-950 lg:pb-10">
      <div
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-0 top-0 h-[640px] bg-gradient-to-b from-brand-50 via-stone-50/50 to-transparent dark:from-brand-900/20 dark:via-stone-950/50 dark:to-transparent"
      />

      <section className="relative isolate overflow-hidden bg-brand-800 text-white">
        {heroImage ? (
          <img
            src={heroImage}
            alt=""
            loading="lazy"
            decoding="async"
            className="absolute inset-0 h-full w-full object-cover opacity-35"
          />
        ) : null}
        <div
          aria-hidden="true"
          className="absolute inset-0 bg-gradient-to-r from-stone-950/90 via-stone-950/70 to-stone-950/30"
        />
        <div
          aria-hidden="true"
          className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-accent-500/30 blur-3xl"
        />

        <div className="relative mx-auto w-full max-w-7xl px-4 pb-5 pt-4 sm:px-6 sm:pb-8 sm:pt-6 lg:px-8">
          <div className="flex items-start justify-between gap-3">
            <div className="flex min-w-0 items-start gap-2.5">
              <span
                className="flex h-14 w-14 shrink-0 items-center justify-center overflow-hidden rounded-2xl bg-brand-600 text-lg font-black text-white shadow-lg ring-2 ring-white/30 sm:h-16 sm:w-16"
                aria-hidden="true"
              >
                {mediaUrl(menu?.restaurant.logo_url) ? (
                  <img
                    src={mediaUrl(menu?.restaurant.logo_url) ?? ""}
                    alt=""
                    className="h-full w-full object-cover"
                  />
                ) : (
                  monogram(menu?.restaurant.name)
                )}
              </span>
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span
                    className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-bold uppercase tracking-wide ${
                      mode === "takeaway"
                        ? "bg-accent-500 text-white ring-1 ring-inset ring-white/20"
                        : "bg-white/15 text-white ring-1 ring-inset ring-white/25"
                    }`}
                  >
                    {mode === "takeaway" ? (
                      <svg viewBox="0 0 16 16" className="h-3 w-3" fill="none" aria-hidden="true">
                        <path d="M3 6h10l-1 8H4L3 6Zm2 0V4.5A3 3 0 0 1 11 4.5V6" stroke="currentColor" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
                      </svg>
                    ) : (
                      <svg viewBox="0 0 16 16" className="h-3 w-3" fill="none" aria-hidden="true">
                        <path d="M3 3h10v10H3zM3 8h10M8 3v10" stroke="currentColor" strokeWidth="1.2" />
                      </svg>
                    )}
                    {heading}
                  </span>
                </div>
                <h1 className="mt-1.5 line-clamp-2 text-xl font-bold leading-tight tracking-tight sm:text-3xl">
                  {menu?.restaurant.name ?? "TableTap"}
                </h1>
                {menu?.restaurant.address ? (
                  <p className="mt-1 line-clamp-1 text-[12px] text-white/70 sm:text-xs">
                    {menu.restaurant.address}
                    {menu.restaurant.phone ? ` · ${menu.restaurant.phone}` : ""}
                  </p>
                ) : null}
              {fromCache ? (
                <p className="mt-0.5 text-[11px] font-medium text-emerald-200">
                  {t("menuCached")}
                  {cachedAt
                    ? ` · ${new Date(cachedAt).toLocaleTimeString(
                        lang === "ne" ? "ne-NP" : "en-GB",
                        { hour: "2-digit", minute: "2-digit" },
                      )}`
                    : ""}
                </p>
              ) : null}
              </div>
            </div>

            <div className="flex shrink-0 items-center gap-1.5 rounded-xl bg-white/10 p-1 ring-1 ring-inset ring-white/15">
              <ThemeToggle />
              <button
                type="button"
                onClick={toggleDataSaver}
                aria-pressed={dataSaver}
                title={t("dataSaver")}
                className={`flex h-9 w-9 items-center justify-center rounded-lg border transition ${
                  dataSaver
                    ? "border-emerald-300/70 bg-emerald-400/20 text-emerald-100"
                    : "border-white/20 text-white/80 hover:bg-white/10"
                }`}
              >
                <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" aria-hidden="true">
                  <path
                    d="M3 16V9m4.5 7V5M12 16v-4m4.5 4V7"
                    stroke="currentColor"
                    strokeWidth="1.7"
                    strokeLinecap="round"
                  />
                </svg>
              </button>

              <div
                className="flex items-center rounded-lg border border-white/20 p-0.5 text-[11px] font-semibold"
                role="group"
                aria-label={t("language")}
              >
                {(["en", "ne"] as Lang[]).map((option) => (
                  <button
                    key={option}
                    type="button"
                    onClick={() => setLang(option)}
                    aria-pressed={lang === option}
                    className={`rounded-md px-1.5 py-1 transition ${
                      lang === option
                        ? "bg-white text-stone-900"
                        : "text-white/75 hover:text-white"
                    }`}
                  >
                    {option === "en" ? "EN" : "NE"}
                  </button>
                ))}
              </div>
            </div>
          </div>

        </div>
      </section>

      <header className="sticky top-0 z-30 border-b border-stone-200 bg-white/95 backdrop-blur dark:border-stone-800 dark:bg-stone-900/95">
        <div className="mx-auto w-full max-w-7xl px-4 py-2.5 sm:px-6 lg:px-8">
          <FilterBar
            lang={lang}
            query={query}
            onQuery={setQuery}
            categories={categoryOptions}
            activeCategory={activeCategory}
            onCategory={selectCategory}
            filterCount={filterCount}
            onOpenFilters={() => setFiltersOpen(true)}
            resultCount={resultCount}
            onReset={resetMenuFilters}
          />
        </div>
      </header>

      <TakeawayStatusBanner
        sessionId={mode === "takeaway" ? (active?.id ?? null) : null}
        lang={lang}
        onOpen={() => setSessionOpen(true)}
      />

      <RetryBanner lang={lang} />

      <div className="relative mx-auto w-full max-w-7xl px-4 pt-4 sm:px-6 lg:px-8">
        <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_340px] lg:items-start lg:gap-6">
          <div className="min-w-0">
        {status === "loading" && !menu ? (
          <div className="grid gap-2.5 sm:grid-cols-2 2xl:grid-cols-3" aria-busy="true">
            {[0, 1, 2, 3, 4, 5].map((key) => (
              <div
                key={key}
                className="h-24 animate-pulse rounded-2xl bg-stone-200/70"
              />
            ))}
          </div>
        ) : null}

        {status === "error" ? (
          <div className="rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
            <p>{error}</p>
            <button
              type="button"
              onClick={() => void load(slug, { mode: protocol, tableToken })}
              className="mt-3 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white"
            >
              {t("retry")}
            </button>
          </div>
        ) : null}

        {showDeals ? (
          <DealsStrip
            combos={deals.combos}
            specials={deals.specials}
            lang={lang}
            onOpen={setSelected}
          />
        ) : null}

        {status === "ready"
          ? categories.map((category) => (
              <section key={category.id} className="mb-6">
                <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-stone-500">
                  {lang === "ne" && category.name_ne ? category.name_ne : category.name}
                </h2>
                <ul className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2 2xl:grid-cols-3">
                  {category.items.map((item) => (
                    <DishCard
                      key={item.id}
                      item={item}
                      lang={lang}
                      dataSaver={dataSaver}
                      onOpen={() => setSelected(item)}
                    />
                  ))}
                </ul>
              </section>
            ))
          : null}

        {status === "ready" && categories.length === 0 ? (
          <div className="mt-10 text-center">
            <p className="text-sm text-stone-500">{t("noResults")}</p>
            {filterCount > 0 || query || activeCategory !== "all" ? (
              <button
                type="button"
                onClick={resetMenuFilters}
                className="mt-3 text-xs font-semibold text-brand-700 underline"
              >
                {t("clearFilters")}
              </button>
            ) : null}
          </div>
        ) : null}

        {menu ? (
          <p className="mt-8 text-center text-[11px] leading-relaxed text-stone-400">
            {menu.restaurant.name}
            {menu.restaurant.address ? ` · ${menu.restaurant.address}` : ""} ·{" "}
            {menu.restaurant.currency} · {t("vat")}{" "}
            {Number(menu.restaurant.vat_percent)}%
            {Number(menu.restaurant.service_charge_percent) > 0
              ? ` · ${t("serviceCharge")} ${Number(
                  menu.restaurant.service_charge_percent,
                )}%`
              : ""}
          </p>
        ) : null}
          </div>

          <aside className="hidden lg:block">
            <div className="sticky top-24 rounded-2xl border border-stone-200 bg-white p-4 shadow-card dark:border-stone-800 dark:bg-stone-900">
              <div className="flex items-baseline justify-between gap-2">
                <h2 className="text-sm font-bold text-stone-900 dark:text-stone-100">
                  {t("yourOrder")}
                </h2>
                <span className="text-[12px] font-medium text-stone-500">
                  {cartCount(lines)} {t("items")}
                </span>
              </div>

              {lines.length === 0 ? (
                <p className="mt-3 rounded-xl bg-stone-50 px-3 py-4 text-center text-xs text-stone-500 dark:bg-stone-800/60">
                  {t("emptyCart")}
                </p>
              ) : (
                <ul className="mt-3 max-h-60 space-y-2 overflow-y-auto pr-1">
                  {lines.map((line) => (
                    <li
                      key={line.key}
                      className="flex items-start justify-between gap-2 text-xs"
                    >
                      <span className="min-w-0">
                        <span className="font-semibold text-stone-800 dark:text-stone-200">
                          {line.quantity} ×{" "}
                        </span>
                        <span className="text-stone-600 dark:text-stone-300">
                          {lang === "ne" && line.nameNe ? line.nameNe : line.name}
                        </span>
                        {line.optionLabels.length > 0 ? (
                          <span className="block text-[11px] text-stone-400">
                            {line.optionLabels.join(", ")}
                          </span>
                        ) : null}
                      </span>
                      <span className="whitespace-nowrap font-semibold text-stone-800 dark:text-stone-200">
                        {formatPaisa(line.unitPaisa * line.quantity)}
                      </span>
                    </li>
                  ))}
                </ul>
              )}

              <div className="mt-3 flex items-center justify-between border-t border-stone-200 pt-2.5 text-sm dark:border-stone-700">
                <span className="text-stone-500">{t("subtotal")}</span>
                <span className="font-bold text-stone-900 dark:text-stone-100">
                  {formatPaisa(cartTotalPaisa(lines))}
                </span>
              </div>

              <button
                type="button"
                onClick={() => setCartOpen(true)}
                disabled={lines.length === 0}
                className="mt-3 w-full rounded-xl bg-brand-600 py-2.5 text-sm font-semibold text-white shadow-sm disabled:bg-stone-300"
              >
                {t("reviewOrder")}
              </button>
              {active ? (
                <button
                  type="button"
                  onClick={() => setSessionOpen(true)}
                  className="mt-2 w-full rounded-xl border border-stone-300 py-2 text-xs font-semibold text-stone-700 dark:border-stone-600 dark:text-stone-200"
                >
                  {t("viewBill")}
                </button>
              ) : null}
            </div>
          </aside>
        </div>
      </div>

      <div className="fixed inset-x-0 bottom-0 z-30 border-t border-stone-200 bg-white/95 backdrop-blur lg:hidden">
        <div className="mx-auto max-w-lg px-4 pb-[calc(env(safe-area-inset-bottom)+0.75rem)] pt-2.5">
          {lines.length > 0 ? (
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setCartOpen(true)}
                className="flex flex-1 items-center justify-between rounded-xl bg-brand-600 px-4 py-3 text-white shadow-sm"
              >
                <span className="text-xs font-medium">
                  {cartCount(lines)} {t("items")}
                </span>
                <span className="text-sm font-bold">{formatPaisa(cartTotalPaisa(lines))}</span>
                <span className="text-xs font-semibold">{t("reviewOrder")} →</span>
              </button>
              {active ? (
                <button
                  type="button"
                  onClick={() => setSessionOpen(true)}
                  className="rounded-xl border border-stone-300 px-3 py-3 text-xs font-semibold text-stone-700"
                >
                  {t("viewBill")}
                </button>
              ) : null}
            </div>
          ) : active ? (
            <button
              type="button"
              onClick={() => setSessionOpen(true)}
              className="w-full rounded-xl border border-brand-200 bg-brand-50 px-4 py-3 text-sm font-semibold text-brand-800"
            >
              {t("viewOrder")} →
            </button>
          ) : (
            <p className="pb-1 text-center text-[12px] text-stone-400">
              {t("callWaiter")}
            </p>
          )}
        </div>
      </div>

      <FilterDrawer
        open={filtersOpen}
        onClose={() => setFiltersOpen(false)}
        lang={lang}
        active={filters}
        onToggle={toggleFilter}
        avoidAllergens={avoidAllergens}
        onToggleAllergen={toggleAllergen}
        allergens={allergenOptions}
        onClear={clearTagFilters}
        resultCount={resultCount}
      />

      <DishDrawer
        item={selected}
        open={Boolean(selected)}
        onClose={() => setSelected(null)}
        lang={lang}
        dataSaver={dataSaver}
        onAdd={(line) => {
          addLine(line);
          setSelected(null);
        }}
      />

      <CartDrawer
        open={cartOpen}
        onClose={() => setCartOpen(false)}
        slug={slug}
        mode={protocol}
        tableToken={tableToken}
        lang={lang}
        vatPercent={menu?.restaurant.vat_percent}
        servicePercent={menu?.restaurant.service_charge_percent}
        onSent={(sessionId) => {
          setCartOpen(false);
          if (sessionId) setSessionOpen(true);
        }}
      />

      <SessionDrawer
        open={sessionOpen}
        onClose={() => setSessionOpen(false)}
        sessionId={active?.id ?? null}
        lang={lang}
      />
    </main>
  );
}

function SubscriptionPaused({ kind }: { kind: "GRACE_PERIOD" | "EXPIRED" }) {
  const grace = kind === "GRACE_PERIOD";
  return (
    <main className="mx-auto flex min-h-dvh max-w-lg flex-col justify-center px-5 py-16">
      <div className="absolute right-4 top-4">
        <ThemeToggle />
      </div>
      <div className="rounded-3xl border border-stone-200 bg-white p-7 text-center shadow-sm dark:border-stone-800 dark:bg-stone-900">
        <span
          className={`mx-auto flex h-14 w-14 items-center justify-center rounded-2xl ${
            grace
              ? "bg-amber-50 text-amber-700 dark:bg-amber-950/40 dark:text-amber-300"
              : "bg-stone-100 text-stone-500 dark:bg-stone-800 dark:text-stone-400"
          }`}
          aria-hidden="true"
        >
          <svg viewBox="0 0 24 24" className="h-7 w-7" fill="none">
            <circle cx="12" cy="12" r="8.5" stroke="currentColor" strokeWidth="1.6" />
            <path
              d="M12 7.5V12l3 1.8"
              stroke="currentColor"
              strokeWidth="1.6"
              strokeLinecap="round"
            />
          </svg>
        </span>

        <p className="mt-4 text-[11px] font-semibold uppercase tracking-[0.2em] text-brand-700 dark:text-brand-300">
          TableTap
        </p>
        <h1 className="mt-1 text-xl font-bold text-stone-900 dark:text-stone-100">
          {grace ? "Online ordering is taking a short break" : "Service temporarily unavailable"}
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-stone-600 dark:text-stone-300">
          {grace
            ? "This restaurant is renewing its TableTap subscription, so new orders are paused for a moment. If you are already seated, your table and open bill are safe — please ask the staff to settle it as usual."
            : "This restaurant's ordering service is paused right now. Please speak to the staff if you are already seated — your open bill can still be settled at the counter."}
        </p>
        <p className="mt-3 text-xs leading-relaxed text-stone-500 dark:text-stone-400" lang="ne">
          यो रेस्टुरेन्टको अनलाइन अर्डर केही समयका लागि रोकिएको छ। पहिले नै बस्नुभएको छ भने कृपया कर्मचारीलाई
          भन्नुहोस् — तपाईंको बिल सुरक्षित छ।
        </p>
        <p className="mt-5 text-[12px] text-stone-400 dark:text-stone-500">
          We are sorry for the inconvenience.
        </p>
      </div>
    </main>
  );
}

function ScanPrompt({ slug }: { slug: string }) {
  return (
    <main className="mx-auto max-w-lg px-4 py-16">
      <p className="text-xs font-semibold uppercase tracking-widest text-brand-700">
        Table menu
      </p>
      <h1 className="mt-2 text-2xl font-bold">Scan the QR code on your table</h1>
      <p className="mt-3 text-sm text-stone-600">
        A table link carries its own access token. Open the link printed on the
        table card, or browse the takeaway menu without one.
      </p>
      <Link
        to={`/r/${slug}/takeaway`}
        className="mt-6 inline-flex rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white"
      >
        Takeaway menu
      </Link>
    </main>
  );
}
