import { useState, type FormEvent } from "react";
import { PasswordInput } from "../../components/ui/PasswordInput";
import { ThemeToggle } from "../../components/ui/ThemeToggle";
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
    setBusy(true);
    setError(null);
    try {
      await signIn(restaurantSlug.trim(), email.trim(), password);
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

        <p className="mt-4 text-center text-[11px] text-stone-400">
          Staff sessions end when the tab closes. Share the counter tablet, not a
          password.
        </p>
      </div>
    </main>
  );
}
