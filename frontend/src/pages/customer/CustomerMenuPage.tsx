import { useEffect, useMemo, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { ThemeToggle } from "../../components/ui/ThemeToggle";
import type { MenuItem } from "../../lib/api";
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
import { DishCard } from "./components/DishCard";
import { DishDrawer } from "./components/DishDrawer";
import { FilterBar } from "./components/FilterBar";
import { RetryBanner } from "./components/RetryBanner";
import { SessionDrawer } from "./components/SessionDrawer";
import {
  matchesDiet,
  matchesSearch,
  type DietFilterId,
} from "./filters";
import { useOnlineStatus } from "./useOnlineStatus";

type CustomerMenuPageProps = {
  mode: "dine_in" | "takeaway";
};

export function CustomerMenuPage({ mode }: CustomerMenuPageProps) {
  const { slug = "", tableCode } = useParams();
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
    clearSession();
  }, [canLoad, storedSession, clearSession, slug, protocol, tableToken]);

  const categories = useMemo(
    () =>
      (menu?.categories ?? [])
        .map((category) => ({
          ...category,
          items: category.items.filter(
            (item) => matchesDiet(item, filters) && matchesSearch(item, query, lang),
          ),
        }))
        .filter((category) => category.items.length > 0),
    [menu, filters, query, lang],
  );

  const resultCount = categories.reduce((sum, category) => sum + category.items.length, 0);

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

  return (
    <main className="mx-auto min-h-dvh max-w-lg bg-stone-50 pb-32">
      <header className="sticky top-0 z-30 border-b border-stone-200 bg-white/95 backdrop-blur">
        <div className="px-4 pb-3 pt-3">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0">
              <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-brand-700">
                {heading}
              </p>
              <h1 className="mt-0.5 truncate text-lg font-bold leading-tight text-stone-900">
                {menu?.restaurant.name ?? "TableTap"}
              </h1>
              {fromCache ? (
                <p className="mt-0.5 text-[10px] font-medium text-emerald-700">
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

            <div className="flex shrink-0 items-center gap-1.5">
              <ThemeToggle />
              <button
                type="button"
                onClick={toggleDataSaver}
                aria-pressed={dataSaver}
                title={t("dataSaver")}
                className={`flex flex-col items-center gap-0.5 rounded-lg border px-2 py-1 text-[9px] font-semibold transition ${
                  dataSaver
                    ? "border-emerald-600 bg-emerald-50 text-emerald-700"
                    : "border-stone-200 text-stone-500"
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
                {t("dataSaver")}
              </button>

              <div
                className="flex items-center rounded-lg border border-stone-200 p-0.5 text-[10px] font-semibold"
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
                        ? "bg-stone-900 text-white"
                        : "text-stone-500 hover:text-stone-800"
                    }`}
                  >
                    {option === "en" ? "EN" : "नेपाली"}
                  </button>
                ))}
              </div>
            </div>
          </div>

          <div className="mt-2.5">
            <FilterBar
              lang={lang}
              query={query}
              onQuery={setQuery}
              active={filters}
              onToggle={toggleFilter}
              resultCount={resultCount}
            />
          </div>
        </div>
      </header>

      <RetryBanner lang={lang} />

      <div className="px-4 pt-3">
        {status === "loading" && !menu ? (
          <div className="space-y-2" aria-busy="true">
            {[0, 1, 2, 3].map((key) => (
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

        {status === "ready"
          ? categories.map((category) => (
              <section key={category.id} className="mb-6">
                <h2 className="mb-2 text-xs font-semibold uppercase tracking-wide text-stone-500">
                  {lang === "ne" && category.name_ne ? category.name_ne : category.name}
                </h2>
                <ul className="space-y-2">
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
            {filters.length > 0 || query ? (
              <button
                type="button"
                onClick={() => {
                  setFilters([]);
                  setQuery("");
                }}
                className="mt-3 text-xs font-semibold text-brand-700 underline"
              >
                {t("all")}
              </button>
            ) : null}
          </div>
        ) : null}

        {menu ? (
          <p className="mt-8 text-center text-[10px] leading-relaxed text-stone-400">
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

      <div className="fixed inset-x-0 bottom-0 z-30 border-t border-stone-200 bg-white/95 backdrop-blur">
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
            <p className="pb-1 text-center text-[11px] text-stone-400">
              {t("callWaiter")}
            </p>
          )}
        </div>
      </div>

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

        <p className="mt-4 text-[10px] font-semibold uppercase tracking-[0.2em] text-brand-700 dark:text-brand-300">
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
        <p className="mt-5 text-[11px] text-stone-400 dark:text-stone-500">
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
