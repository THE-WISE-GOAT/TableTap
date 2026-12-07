import { useEffect, useState } from "react";
import { Link, Navigate, useParams } from "react-router-dom";
import { ThemeToggle } from "../../components/ui/ThemeToggle";
import { AnalyticsView } from "../admin/AnalyticsView";
import { MenuBuilderView } from "../admin/MenuBuilderView";
import { ModifierBuilderView } from "../admin/ModifierBuilderView";
import { SettingsView } from "../admin/SettingsView";
import { SubscriptionBanner } from "../admin/SubscriptionBanner";
import { SubscriptionView } from "../admin/SubscriptionView";
import { TeamView } from "../admin/TeamView";
import { useStaffAuth } from "./auth";
import { BillsView } from "./BillsView";
import { KdsView } from "./KdsView";
import { LoginView } from "./LoginView";
import { StockView } from "./StockView";
import { TablesView } from "./TablesView";
import { Badge } from "./ui";

type View =
  | "kds"
  | "bills"
  | "tables"
  | "stock"
  | "menu"
  | "modifiers"
  | "team"
  | "settings"
  | "analytics"
  | "subscription";

type NavItem = { id: View; label: string; adminOnly?: boolean };

const NAV: NavItem[] = [
  { id: "kds", label: "Kitchen" },
  { id: "bills", label: "Bills" },
  { id: "tables", label: "Tables & QR" },
  { id: "stock", label: "Stock" },
  { id: "menu", label: "Menu", adminOnly: true },
  { id: "modifiers", label: "Modifiers", adminOnly: true },
  { id: "team", label: "Team", adminOnly: true },
  { id: "settings", label: "Settings", adminOnly: true },
  { id: "analytics", label: "Analytics", adminOnly: true },
  { id: "subscription", label: "Subscription & Billing", adminOnly: true },
];

export function StaffWorkspace({ mode }: { mode: "staff" | "admin" }) {
  const { slug = "" } = useParams();
  const session = useStaffAuth((state) => state.session);
  const notice = useStaffAuth((state) => state.notice);
  const signOut = useStaffAuth((state) => state.signOut);
  const [view, setView] = useState<View>("kds");

  useEffect(() => {
    const onUnauthorized = () =>
      signOut("Your session expired. Sign in again to keep service running.");
    window.addEventListener("tabletap:staff-unauthorized", onUnauthorized);
    return () =>
      window.removeEventListener("tabletap:staff-unauthorized", onUnauthorized);
  }, [signOut]);

  if (!session) {
    return <LoginView slug={slug} area={mode} notice={notice} />;
  }

  // The token belongs to one restaurant. Never render Restaurant A's workspace
  // under Restaurant B's URL: send the session to its own slug instead.
  if (session.restaurant.slug !== slug) {
    return <Navigate to={`/${mode}/${session.restaurant.slug}`} replace />;
  }

  if (mode === "admin" && session.user.role !== "ADMIN") {
    return (
      <main className="mx-auto flex min-h-dvh max-w-md flex-col justify-center px-4 py-16 text-center">
        <p className="text-xs font-semibold uppercase tracking-widest text-brand-700">
          Owner area
        </p>
        <h1 className="mt-2 text-2xl font-bold">Admin access required</h1>
        <p className="mt-2 text-sm text-stone-600">
          {session.user.full_name} is signed in as staff. The kitchen screens are
          still available.
        </p>
        <div className="mt-6 flex justify-center gap-2">
          <Link
            to={`/staff/${session.restaurant.slug}`}
            className="rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white"
          >
            Open staff view
          </Link>
          <button
            type="button"
            onClick={() => signOut("Signed out.")}
            className="rounded-xl border border-stone-300 px-4 py-2.5 text-sm font-semibold text-stone-700"
          >
            Sign out
          </button>
        </div>
      </main>
    );
  }

  const nav = NAV.filter((item) => !item.adminOnly || session.user.role === "ADMIN");
  const activeView = nav.some((item) => item.id === view) ? view : "kds";

  return (
    <div className="min-h-dvh bg-stone-100">
      <header className="sticky top-0 z-30 border-b border-stone-200 bg-white/95 backdrop-blur">
        <div className="mx-auto max-w-7xl px-4 pt-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-brand-600 text-sm font-black text-white">
                TT
              </span>
              <div className="leading-tight">
                <p className="text-sm font-bold text-stone-900">
                  {session.restaurant.name}
                </p>
                <p className="text-[10px] text-stone-500">
                  {mode === "admin" ? "Owner console" : "Staff floor"} ·{" "}
                  {session.restaurant.slug}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <div className="hidden text-right sm:block">
                <p className="text-xs font-semibold text-stone-800">
                  {session.user.full_name}
                </p>
                <p className="text-[10px] text-stone-500">{session.user.email}</p>
              </div>
              <Badge tone={session.user.role === "ADMIN" ? "brand" : "neutral"}>
                {session.user.role}
              </Badge>
              {mode === "staff" && session.user.role === "ADMIN" ? (
                <Link
                  to={`/admin/${session.restaurant.slug}`}
                  className="rounded-lg border border-stone-300 px-2.5 py-1.5 text-[11px] font-semibold text-stone-700"
                >
                  Owner
                </Link>
              ) : null}
              {mode === "admin" ? (
                <Link
                  to={`/staff/${session.restaurant.slug}`}
                  className="rounded-lg border border-stone-300 px-2.5 py-1.5 text-[11px] font-semibold text-stone-700"
                >
                  Staff view
                </Link>
              ) : null}
              <ThemeToggle />
              <button
                type="button"
                onClick={() => signOut()}
                className="rounded-lg px-2.5 py-1.5 text-[11px] font-semibold text-stone-500 hover:bg-stone-100"
              >
                Sign out
              </button>
            </div>
          </div>

          <nav
            className="-mx-4 mt-2 flex gap-1 overflow-x-auto px-4 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
            aria-label="Sections"
          >
            {nav.map((item) => {
              const selected = activeView === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setView(item.id)}
                  aria-current={selected ? "page" : undefined}
                  className={`shrink-0 border-b-2 px-3 py-2 text-xs font-semibold transition ${
                    selected
                      ? "border-brand-600 text-brand-800"
                      : "border-transparent text-stone-500 hover:text-stone-800"
                  }`}
                >
                  {item.label}
                </button>
              );
            })}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-5">
        {mode === "admin" ? (
          <SubscriptionBanner
            token={session.token}
            onOpenSubscription={() => setView("subscription")}
          />
        ) : null}
        {activeView === "kds" ? (
          <KdsView token={session.token} slug={session.restaurant.slug} />
        ) : null}
        {activeView === "bills" ? (
          <BillsView token={session.token} slug={session.restaurant.slug} />
        ) : null}
        {activeView === "tables" ? (
          <TablesView
            token={session.token}
            slug={session.restaurant.slug}
            restaurantName={session.restaurant.name}
          />
        ) : null}
        {activeView === "stock" ? (
          <StockView token={session.token} slug={session.restaurant.slug} />
        ) : null}
        {activeView === "menu" ? (
          <MenuBuilderView token={session.token} slug={session.restaurant.slug} />
        ) : null}
        {activeView === "modifiers" ? (
          <ModifierBuilderView token={session.token} slug={session.restaurant.slug} />
        ) : null}
        {activeView === "team" ? (
          <TeamView token={session.token} slug={session.restaurant.slug} />
        ) : null}
        {activeView === "settings" ? (
          <SettingsView token={session.token} slug={session.restaurant.slug} />
        ) : null}
        {activeView === "analytics" ? (
          <AnalyticsView token={session.token} slug={session.restaurant.slug} />
        ) : null}
        {activeView === "subscription" ? (
          <SubscriptionView token={session.token} slug={session.restaurant.slug} />
        ) : null}
      </main>
    </div>
  );
}
