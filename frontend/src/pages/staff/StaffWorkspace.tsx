import { useEffect, useState } from "react";
import { Link, Navigate, useParams } from "react-router-dom";
import { ProfileDialog } from "../../components/ProfileDialog";
import { ThemeToggle } from "../../components/ui/ThemeToggle";
import { mediaUrl } from "../../lib/api";
import { applyBranding, monogram } from "../../lib/branding";
import { AnalyticsView } from "../admin/AnalyticsView";
import { MenuBuilderView } from "../admin/MenuBuilderView";
import { ModifierBuilderView } from "../admin/ModifierBuilderView";
import { SettingsView } from "../admin/SettingsView";
import { SubscriptionBanner } from "../admin/SubscriptionBanner";
import { SubscriptionView } from "../admin/SubscriptionView";
import { TeamView } from "../admin/TeamView";
import {
  changeMyPassword,
  updateMyProfile,
  uploadMyAvatar,
} from "./staffApi";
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

export function StaffWorkspace({
  mode,
  slug: slugProp,
}: {
  mode: "staff" | "admin";
  /** Set on a tenant subdomain, where the host already identifies the tenant. */
  slug?: string;
}) {
  const params = useParams();
  const slug = slugProp ?? params.slug ?? "";
  const session = useStaffAuth((state) => state.session);
  const notice = useStaffAuth((state) => state.notice);
  const signOut = useStaffAuth((state) => state.signOut);
  const updateUser = useStaffAuth((state) => state.updateUser);
  const updateToken = useStaffAuth((state) => state.updateToken);
  const [view, setView] = useState<View>("kds");
  const [profileOpen, setProfileOpen] = useState(false);

  // Owner and staff screens use the same saved tenant colours as the diner app.
  useEffect(() => {
    applyBranding(session?.restaurant ?? null);
  }, [
    session?.restaurant.primary_color,
    session?.restaurant.accent_color,
    session?.restaurant,
  ]);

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
  // under Restaurant B's URL: send the session to its own slug instead. On a
  // tenant host there is only one slug, so fall back to the sign-in screen.
  if (session.restaurant.slug !== slug) {
    if (slugProp) {
      return (
        <LoginView
          slug={slug}
          area={mode}
          notice="That session belongs to another restaurant. Sign in for this one."
        />
      );
    }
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
            to={slugProp ? "/staff" : `/staff/${session.restaurant.slug}`}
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
  // On a tenant host the slug is implicit: /admin and /staff, not /admin/<slug>.
  const areaPath = (area: "admin" | "staff") =>
    slugProp ? `/${area}` : `/${area}/${session.restaurant.slug}`;

  return (
    <div className="min-h-dvh bg-stone-100 dark:bg-stone-950">
      <header className="sticky top-0 z-30 border-b border-stone-200 bg-white/95 backdrop-blur dark:border-stone-800 dark:bg-stone-900/95">
        <div className="h-0.5 bg-gradient-to-r from-brand-600 via-brand-500 to-accent-500" />
        <div className="mx-auto max-w-7xl px-4 pt-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex min-w-0 items-center gap-2.5">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-xl bg-brand-600 text-sm font-black text-white shadow-sm">
                {mediaUrl(session.restaurant.logo_url ?? null) ? (
                  <img
                    src={mediaUrl(session.restaurant.logo_url ?? null) ?? ""}
                    alt=""
                    className="h-full w-full object-cover"
                  />
                ) : (
                  monogram(session.restaurant.name)
                )}
              </span>
              <div className="min-w-0 leading-tight">
                <p className="truncate text-sm font-bold text-stone-900 dark:text-stone-100">
                  {session.restaurant.name}
                </p>
                <p className="text-[11px] text-stone-500">
                  {mode === "admin" ? "Owner console" : "Staff floor"} ·{" "}
                  <span className="font-semibold text-accent-600 dark:text-accent-400">
                    {session.restaurant.slug}
                  </span>
                </p>
              </div>
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setProfileOpen(true)}
                className="flex items-center gap-2 rounded-xl p-1 transition hover:bg-stone-100 dark:hover:bg-stone-800"
                aria-label="Open your profile"
              >
                <span className="flex h-9 w-9 shrink-0 items-center justify-center overflow-hidden rounded-full bg-brand-600 text-[12px] font-black text-white">
                  {mediaUrl(session.user.avatar_url ?? null) ? (
                    <img
                      src={mediaUrl(session.user.avatar_url ?? null) ?? ""}
                      alt=""
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    monogram(session.user.full_name)
                  )}
                </span>
                <span className="hidden text-right sm:block">
                  <span className="block text-xs font-semibold text-stone-800 dark:text-stone-200">
                    {session.user.full_name}
                  </span>
                  <span className="block text-[11px] text-stone-500">
                    {session.user.email}
                  </span>
                </span>
                <Badge tone={session.user.role === "ADMIN" ? "brand" : "neutral"}>
                  {session.user.role}
                </Badge>
              </button>
              {mode === "staff" && session.user.role === "ADMIN" ? (
                <Link
                  to={areaPath("admin")}
                  className="rounded-lg border border-stone-300 px-2.5 py-1.5 text-[12px] font-semibold text-stone-700"
                >
                  Owner
                </Link>
              ) : null}
              {mode === "admin" ? (
                <Link
                  to={areaPath("staff")}
                  className="rounded-lg border border-stone-300 px-2.5 py-1.5 text-[12px] font-semibold text-stone-700"
                >
                  Staff view
                </Link>
              ) : null}
              <ThemeToggle />
              <button
                type="button"
                onClick={() => signOut()}
                className="rounded-lg px-2.5 py-1.5 text-[12px] font-semibold text-stone-500 hover:bg-stone-100"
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
                  className={`shrink-0 rounded-lg px-3 py-2 text-xs font-semibold transition ${
                    selected
                      ? "bg-brand-600 text-white shadow-sm"
                      : "text-stone-500 hover:bg-stone-100 hover:text-stone-800 dark:hover:bg-stone-800"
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

      <ProfileDialog
        open={profileOpen}
        onClose={() => setProfileOpen(false)}
        user={session.user}
        onSaveName={async (fullName) => {
          const updated = await updateMyProfile(session.token, fullName);
          updateUser({
            full_name: updated.full_name,
            avatar_url: updated.avatar_url ?? null,
          });
          return {
            full_name: updated.full_name,
            avatar_url: updated.avatar_url ?? null,
          };
        }}
        onUploadAvatar={async (file) => {
          const updated = await uploadMyAvatar(session.token, file);
          updateUser({
            full_name: updated.full_name,
            avatar_url: updated.avatar_url ?? null,
          });
          return {
            full_name: updated.full_name,
            avatar_url: updated.avatar_url ?? null,
          };
        }}
        onChangePassword={async (currentPassword, newPassword) => {
          const result = await changeMyPassword(
            session.token,
            currentPassword,
            newPassword,
          );
          // The change ends every other session; keep this tab signed in.
          updateToken(result.access_token);
        }}
      />
    </div>
  );
}
