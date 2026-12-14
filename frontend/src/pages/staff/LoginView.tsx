import { useState, type FormEvent } from "react";
import { PasswordInput } from "../../components/ui/PasswordInput";
import { ThemeToggle } from "../../components/ui/ThemeToggle";
import { DEMO_MODE, DEMO_RESTAURANTS, demoRestaurant } from "../../lib/demo";
import { useStaffAuth } from "./auth";
import { Button, Card, Field, inputClass } from "./ui";

export function LoginView({
  slug,
  area,
  notice,
}: {
  slug: string;
  area: "staff" | "admin";
  notice: string | null;
}) {
  const signIn = useStaffAuth((state) => state.signIn);
  const [restaurantSlug, setRestaurantSlug] = useState(slug);
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function submit(event: FormEvent) {
    event.preventDefault();
    await quickLogin(restaurantSlug.trim(), email.trim(), password);
  }

  async function quickLogin(
    targetSlug: string,
    targetEmail: string,
    targetPassword: string,
  ) {
    setBusy(true);
    setError(null);
    setRestaurantSlug(targetSlug);
    setEmail(targetEmail);
    setPassword(targetPassword);
    try {
      await signIn(targetSlug, targetEmail, targetPassword);
    } catch (signInError) {
      setError(
        signInError instanceof Error
          ? signInError.message
          : "Sign-in failed. Check your email and password.",
      );
    } finally {
      setBusy(false);
    }
  }

  const demo = demoRestaurant(slug);

  return (
    <main className="relative flex min-h-dvh items-center justify-center bg-stone-100 px-4 py-10 dark:bg-stone-950">
      <div className="absolute right-4 top-4">
        <ThemeToggle />
      </div>
      <div className="w-full max-w-sm">
        <div className="mb-5 text-center">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-brand-700">
            TableTap
          </p>
          <h1 className="mt-1 text-2xl font-bold text-stone-900">
            {area === "admin" ? "Owner sign in" : "Staff sign in"}
          </h1>
          <p className="mt-1 text-xs text-stone-500">
            {area === "admin"
              ? "Menu, team, settings and reports."
              : "Kitchen display, bills and tables."}
          </p>
        </div>

        <Card className="p-5">
          {notice ? (
            <p className="mb-3 rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">
              {notice}
            </p>
          ) : null}

          <form onSubmit={(event) => void submit(event)} className="space-y-3">
            <Field label="Restaurant">
              <input
                value={restaurantSlug}
                onChange={(event) => setRestaurantSlug(event.target.value)}
                className={inputClass}
                autoCapitalize="none"
                autoCorrect="off"
                required
                placeholder="himalayan-spice"
              />
            </Field>
            <Field label="Email">
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                className={inputClass}
                autoComplete="username"
                required
                placeholder="you@restaurant.com"
              />
            </Field>
            <Field label="Password">
              <PasswordInput
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                className={inputClass}
                autoComplete="current-password"
                required
              />
            </Field>

            {error ? (
              <p className="rounded-lg bg-red-50 px-3 py-2 text-xs font-medium text-red-700">
                {error}
              </p>
            ) : null}

            <Button type="submit" size="lg" className="w-full" loading={busy}>
              Sign in
            </Button>
          </form>
        </Card>

        {DEMO_MODE && demo ? (
          <div className="mt-3 rounded-2xl border border-dashed border-brand-200 bg-brand-50/60 p-3 dark:border-brand-800 dark:bg-brand-900/20">
            <div className="flex items-center justify-between gap-2">
              <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-brand-700 dark:text-brand-300">
                Demo logins
              </p>
              <span className="rounded-full bg-white/70 px-2 py-0.5 text-[10px] font-semibold text-brand-700 dark:bg-stone-900/60 dark:text-brand-300">
                {demo.template}
              </span>
            </div>
            <p className="mt-1 text-[12px] text-stone-600 dark:text-stone-400">
              {demo.label}. One tap fills the form and signs in.
            </p>
            <div className="mt-2 grid grid-cols-2 gap-2">
              <button
                type="button"
                disabled={busy}
                onClick={() =>
                  void quickLogin(
                    demo.slug,
                    demo.admin.email,
                    demo.admin.password,
                  )
                }
                className="rounded-xl bg-brand-600 px-3 py-2 text-xs font-semibold text-white shadow-sm disabled:opacity-60"
              >
                Demo owner
              </button>
              <button
                type="button"
                disabled={busy}
                onClick={() =>
                  void quickLogin(
                    demo.slug,
                    demo.staff.email,
                    demo.staff.password,
                  )
                }
                className="rounded-xl border border-brand-200 bg-white px-3 py-2 text-xs font-semibold text-brand-700 disabled:opacity-60 dark:border-brand-800 dark:bg-stone-900 dark:text-brand-300"
              >
                Demo staff
              </button>
            </div>
          </div>
        ) : null}

        {DEMO_MODE ? (
          <div className="mt-2 flex flex-wrap justify-center gap-1.5">
            {DEMO_RESTAURANTS.map((item) => (
              <button
                key={item.slug}
                type="button"
                onClick={() => setRestaurantSlug(item.slug)}
                className={`rounded-full border px-2.5 py-1 text-[11px] font-medium ${
                  restaurantSlug === item.slug
                    ? "border-brand-600 bg-brand-600 text-white"
                    : "border-stone-200 bg-white text-stone-500 dark:border-stone-700 dark:bg-stone-900 dark:text-stone-400"
                }`}
              >
                {item.slug}
              </button>
            ))}
          </div>
        ) : null}

        <p className="mt-4 text-center text-[12px] text-stone-400">
          Staff sessions end when the tab closes. Share the counter tablet, not a
          password.
        </p>
      </div>
    </main>
  );
}
