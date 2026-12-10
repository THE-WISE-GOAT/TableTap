import { useState, type FormEvent } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { PasswordInput } from "../../components/ui/PasswordInput";
import { ThemeToggle } from "../../components/ui/ThemeToggle";
import { DEMO_MODE, SUPERADMIN_DEMO } from "../../lib/demo";
import { Button, Card, Field, inputClass } from "../staff/ui";
import { useSuperadminAuth } from "./auth";

export function SuperadminLoginPage() {
  const session = useSuperadminAuth((state) => state.session);
  const signIn = useSuperadminAuth((state) => state.signIn);
  const navigate = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  if (session) return <Navigate to="/superadmin" replace />;

  async function submit(event: FormEvent) {
    event.preventDefault();
    await quickSignIn(email, password);
  }

  async function quickSignIn(targetEmail: string, targetPassword: string) {
    setBusy(true);
    setError(null);
    setEmail(targetEmail);
    setPassword(targetPassword);
    try {
      await signIn(targetEmail, targetPassword);
      navigate("/superadmin", { replace: true });
    } catch (signInError) {
      setError(
        signInError instanceof Error
          ? signInError.message
          : "Sign-in failed. Check your platform credentials.",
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
          <span className="mx-auto flex h-11 w-11 items-center justify-center rounded-2xl bg-stone-900 text-sm font-black text-white dark:bg-stone-100 dark:text-stone-900">
            TT
          </span>
          <p className="mt-3 text-[10px] font-semibold uppercase tracking-[0.24em] text-brand-700">
            TableTap Platform
          </p>
          <h1 className="mt-1 text-2xl font-bold text-stone-900">Superadmin sign in</h1>
          <p className="mt-1 text-xs text-stone-500">
            Tenants, subscriptions and renewal approvals.
          </p>
        </div>

        <Card className="p-5">
          <form onSubmit={(event) => void submit(event)} className="space-y-3">
            <Field label="Platform email">
              <input
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                className={inputClass}
                autoComplete="username"
                autoCapitalize="none"
                required
                placeholder="superadmin@tabletap.test"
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
              <p className="rounded-lg bg-red-50 px-3 py-2 text-xs font-medium text-red-700 dark:bg-red-950/40 dark:text-red-300">
                {error}
              </p>
            ) : null}

            <Button type="submit" size="lg" className="w-full" loading={busy}>
              Sign in to platform
            </Button>
          </form>

          {DEMO_MODE ? (
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                void quickSignIn(SUPERADMIN_DEMO.email, SUPERADMIN_DEMO.password)
              }
              className="mt-3 w-full rounded-xl border border-dashed border-brand-200 bg-brand-50/60 px-3 py-2 text-xs font-semibold text-brand-700 disabled:opacity-60 dark:border-brand-800 dark:bg-brand-900/20 dark:text-brand-300"
            >
              Demo superadmin · {SUPERADMIN_DEMO.email}
            </button>
          ) : null}
        </Card>

        <p className="mt-4 text-center text-[11px] text-stone-400">
          This is a separate account from restaurant staff and owners.{" "}
          <Link to="/" className="underline hover:text-stone-600 dark:hover:text-stone-200">
            Back to TableTap
          </Link>
        </p>
      </div>
    </main>
  );
}
