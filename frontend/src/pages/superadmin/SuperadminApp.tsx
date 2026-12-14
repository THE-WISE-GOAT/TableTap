import { useEffect, useState } from "react";
import { Link, Navigate } from "react-router-dom";
import { ProfileDialog } from "../../components/ProfileDialog";
import { ThemeToggle } from "../../components/ui/ThemeToggle";
import { mediaUrl } from "../../lib/api";
import { resetBranding } from "../../lib/branding";
import { STAFF_BOOTSTRAP_KEY } from "../staff/auth";
import { Button } from "../staff/ui";
import { useSuperadminAuth } from "./auth";
import { OverviewView } from "./OverviewView";
import { PaymentsView } from "./PaymentsView";
import { RestaurantsView } from "./RestaurantsView";
import {
  changeSuperadminPassword,
  demoAdminToken,
  updateSuperadminProfile,
  uploadSuperadminAvatar,
} from "./superadminApi";

type Tab = "overview" | "restaurants" | "payments";

const TABS: { id: Tab; label: string }[] = [
  { id: "overview", label: "Overview" },
  { id: "restaurants", label: "Restaurants & hotels" },
  { id: "payments", label: "Payments" },
];

export function SuperadminApp() {
  const session = useSuperadminAuth((state) => state.session);
  const signOut = useSuperadminAuth((state) => state.signOut);
  const updateAdmin = useSuperadminAuth((state) => state.updateAdmin);
  const updateToken = useSuperadminAuth((state) => state.updateToken);
  const [tab, setTab] = useState<Tab>("overview");
  const [profileOpen, setProfileOpen] = useState(false);
  const [demoBusy, setDemoBusy] = useState(false);
  const [demoError, setDemoError] = useState<string | null>(null);

  // The platform console keeps its own identity, never a tenant's colours.
  useEffect(() => {
    resetBranding();
  }, []);

  useEffect(() => {
    const onUnauthorized = () => signOut();
    window.addEventListener("tabletap:superadmin-unauthorized", onUnauthorized);
    return () =>
      window.removeEventListener(
        "tabletap:superadmin-unauthorized",
        onUnauthorized,
      );
  }, [signOut]);

  if (!session) return <Navigate to="/superadmin/login" replace />;

  async function viewAsAdmin() {
    setDemoBusy(true);
    setDemoError(null);
    try {
      const result = await demoAdminToken(session!.token);
      const bootstrap = {
        token: result.access_token,
        user: {
          id: result.user.id,
          full_name: result.user.full_name,
          email: result.user.email,
          role: "ADMIN" as const,
        },
        restaurant: {
          id: result.restaurant.id,
          name: result.restaurant.name,
          slug: result.restaurant.slug,
        },
      };
      // The new tab has its own sessionStorage, so the ready session travels
      // through localStorage and is removed as the admin app adopts it.
      window.localStorage.setItem(STAFF_BOOTSTRAP_KEY, JSON.stringify(bootstrap));
      window.open("/admin/superrestro", "_blank", "noopener,noreferrer");
    } catch (error) {
      setDemoError(
        error instanceof Error
          ? error.message
          : "The demo tenant could not be opened. Run seed.py first.",
      );
    } finally {
      setDemoBusy(false);
    }
  }

  return (
    <div className="min-h-dvh bg-stone-100 dark:bg-stone-950">
      <header className="sticky top-0 z-30 border-b border-stone-200 bg-white/95 backdrop-blur dark:border-stone-800 dark:bg-stone-900/95">
        <div className="h-0.5 bg-gradient-to-r from-stone-900 via-stone-700 to-brand-600 dark:from-stone-100 dark:via-stone-400" />
        <div className="mx-auto max-w-7xl px-4 pt-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-stone-900 text-sm font-black text-white dark:bg-stone-100 dark:text-stone-900">
                TT
              </span>
              <button
                type="button"
                onClick={() => setProfileOpen(true)}
                className="flex items-center gap-2 rounded-xl p-1 text-left transition hover:bg-stone-100 dark:hover:bg-stone-800"
                aria-label="Open your profile"
              >
                <span className="flex h-8 w-8 shrink-0 items-center justify-center overflow-hidden rounded-full bg-stone-900 text-[11px] font-black text-white dark:bg-stone-100 dark:text-stone-900">
                  {mediaUrl(session.admin.avatar_url ?? null) ? (
                    <img
                      src={mediaUrl(session.admin.avatar_url ?? null) ?? ""}
                      alt=""
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    session.admin.full_name
                      .split(/\s+/)
                      .filter(Boolean)
                      .slice(0, 2)
                      .map((word) => word[0]?.toUpperCase())
                      .join("")
                  )}
                </span>
                <span className="leading-tight">
                  <span className="block text-sm font-bold text-stone-900 dark:text-stone-100">
                    TableTap Platform
                  </span>
                  <span className="block text-[11px] text-stone-500">
                    Superadmin · {session.admin.email}
                  </span>
                </span>
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <Button
                size="sm"
                variant="secondary"
                loading={demoBusy}
                onClick={() => void viewAsAdmin()}
              >
                View as Admin (SuperRestro Demo)
              </Button>
              <ThemeToggle />
              <Link
                to="/"
                className="rounded-lg px-2.5 py-1.5 text-[12px] font-semibold text-stone-500 hover:bg-stone-100 dark:hover:bg-stone-800"
              >
                Platform home
              </Link>
              <button
                type="button"
                onClick={() => signOut()}
                className="rounded-lg px-2.5 py-1.5 text-[12px] font-semibold text-stone-500 hover:bg-stone-100 dark:hover:bg-stone-800"
              >
                Sign out
              </button>
            </div>
          </div>

          {demoError ? (
            <p className="mt-2 rounded-lg bg-red-50 px-3 py-2 text-[12px] font-medium text-red-700 dark:bg-red-950/40 dark:text-red-300">
              {demoError}
            </p>
          ) : null}

          <nav
            className="-mx-4 mt-2 flex gap-1 overflow-x-auto px-4 [scrollbar-width:none] [&::-webkit-scrollbar]:hidden"
            aria-label="Platform sections"
          >
            {TABS.map((item) => {
              const selected = tab === item.id;
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setTab(item.id)}
                  aria-current={selected ? "page" : undefined}
                  className={`shrink-0 rounded-lg px-3 py-2 text-xs font-semibold transition ${
                    selected
                      ? "bg-stone-900 text-white shadow-sm dark:bg-stone-100 dark:text-stone-900"
                      : "text-stone-500 hover:bg-stone-100 hover:text-stone-800 dark:hover:bg-stone-800 dark:hover:text-stone-200"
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
        {tab === "overview" ? <OverviewView token={session.token} /> : null}
        {tab === "restaurants" ? (
          <RestaurantsView token={session.token} />
        ) : null}
        {tab === "payments" ? <PaymentsView token={session.token} /> : null}
      </main>

      <ProfileDialog
        open={profileOpen}
        onClose={() => setProfileOpen(false)}
        user={session.admin}
        onSaveName={async (fullName) => {
          const updated = await updateSuperadminProfile(session.token, fullName);
          updateAdmin({
            full_name: updated.full_name,
            avatar_url: updated.avatar_url ?? null,
          });
          return {
            full_name: updated.full_name,
            avatar_url: updated.avatar_url ?? null,
          };
        }}
        onUploadAvatar={async (file) => {
          const updated = await uploadSuperadminAvatar(session.token, file);
          updateAdmin({
            full_name: updated.full_name,
            avatar_url: updated.avatar_url ?? null,
          });
          return {
            full_name: updated.full_name,
            avatar_url: updated.avatar_url ?? null,
          };
        }}
        onChangePassword={async (currentPassword, newPassword) => {
          const result = await changeSuperadminPassword(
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
