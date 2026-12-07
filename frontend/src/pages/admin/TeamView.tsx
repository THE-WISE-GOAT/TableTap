import { useCallback, useEffect, useState } from "react";
import { PasswordInput } from "../../components/ui/PasswordInput";
import {
  createStaffMember,
  fetchStaffMembers,
  updateStaffMember,
  type Role,
  type StaffMember,
} from "../staff/staffApi";
import {
  Badge,
  Button,
  Card,
  ErrorNote,
  Field,
  SectionHeader,
  Spinner,
  Toggle,
  inputClass,
} from "../staff/ui";

export function TeamView({ token, slug }: { token: string; slug: string }) {
  const [members, setMembers] = useState<StaffMember[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    password: "",
    role: "STAFF" as Role,
  });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setMembers(await fetchStaffMembers(token, slug));
      setError(null);
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "Could not load the team.",
      );
    } finally {
      setLoading(false);
    }
  }, [token, slug]);

  useEffect(() => {
    void load();
  }, [load]);

  async function patch(
    member: StaffMember,
    payload: { role?: Role; is_active?: boolean },
  ) {
    setBusyId(member.id);
    setError(null);
    setMessage(null);
    try {
      const updated = await updateStaffMember(token, member.id, payload);
      setMembers((previous) =>
        previous.map((entry) => (entry.id === member.id ? updated : entry)),
      );
      setMessage(`Updated ${updated.full_name}.`);
    } catch (patchError) {
      setError(
        patchError instanceof Error
          ? patchError.message
          : "The account could not be updated.",
      );
    } finally {
      setBusyId(null);
    }
  }

  async function addMember() {
    if (!form.full_name.trim() || !form.email.trim() || form.password.length < 8) {
      setError("Name, email and a password of at least 8 characters are required.");
      return;
    }
    setCreating(true);
    setError(null);
    setMessage(null);
    try {
      const created = await createStaffMember(token, slug, {
        full_name: form.full_name.trim(),
        email: form.email.trim(),
        password: form.password,
        role: form.role,
      });
      setMembers((previous) => [...previous, created]);
      setMessage(`${created.full_name} can now sign in as ${created.role}.`);
      setForm({ full_name: "", email: "", password: "", role: "STAFF" });
    } catch (createError) {
      setError(
        createError instanceof Error
          ? createError.message
          : "The account could not be created.",
      );
    } finally {
      setCreating(false);
    }
  }

  return (
    <div>
      <SectionHeader
        title="Team"
        hint="Cooks and cashiers get access to the floor screens; admins also get this console."
        actions={
          <Button size="sm" variant="secondary" onClick={() => void load()}>
            Refresh
          </Button>
        }
      />

      {message ? (
        <p className="mb-3 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800">
          {message}
        </p>
      ) : null}
      {error ? (
        <div className="mb-3">
          <ErrorNote message={error} onRetry={() => void load()} />
        </div>
      ) : null}

      <Card className="mb-4 p-4">
        <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-stone-500">
          Add an account
        </p>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <Field label="Full name">
            <input
              value={form.full_name}
              onChange={(event) =>
                setForm((current) => ({ ...current, full_name: event.target.value }))
              }
              className={inputClass}
              placeholder="Sita Gurung"
            />
          </Field>
          <Field label="Email">
            <input
              type="email"
              value={form.email}
              onChange={(event) =>
                setForm((current) => ({ ...current, email: event.target.value }))
              }
              className={inputClass}
              autoCapitalize="none"
              placeholder="sita@restaurant.com"
            />
          </Field>
          <Field label="Temporary password" hint="At least 8 characters">
            <PasswordInput
              value={form.password}
              onChange={(event) =>
                setForm((current) => ({ ...current, password: event.target.value }))
              }
              className={inputClass}
              placeholder="shift-2026"
              autoComplete="new-password"
            />
          </Field>
          <div className="flex items-end gap-2">
            <Field label="Role" className="flex-1">
              <select
                value={form.role}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    role: event.target.value as Role,
                  }))
                }
                className={inputClass}
              >
                <option value="STAFF">Staff</option>
                <option value="ADMIN">Admin</option>
              </select>
            </Field>
            <Button loading={creating} onClick={() => void addMember()}>
              Add
            </Button>
          </div>
        </div>
        <p className="mt-2 text-[10px] text-stone-400">
          Passwords are hashed with Argon2. Share the temporary password in person
          and change it from Settings in a later release.
        </p>
      </Card>

      {loading && members.length === 0 ? <Spinner label="Loading team…" /> : null}

      <Card className="divide-y divide-stone-100">
        {members.map((member) => (
          <div key={member.id} className="flex flex-wrap items-center gap-3 px-4 py-3">
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-semibold text-stone-900">
                {member.full_name}
                {member.is_active ? null : (
                  <span className="ml-2 text-[10px] font-medium text-red-600">
                    disabled
                  </span>
                )}
              </p>
              <p className="truncate text-[11px] text-stone-500">{member.email}</p>
            </div>

            <Badge tone={member.role === "ADMIN" ? "brand" : "neutral"}>
              {member.role}
            </Badge>

            <select
              value={member.role}
              disabled={busyId === member.id}
              onChange={(event) =>
                void patch(member, { role: event.target.value as Role })
              }
              aria-label={`Role for ${member.full_name}`}
              className="rounded-lg border border-stone-200 px-2 py-1 text-[11px]"
            >
              <option value="STAFF">Staff</option>
              <option value="ADMIN">Admin</option>
            </select>

            <Toggle
              checked={member.is_active}
              label={`${member.full_name} active`}
              disabled={busyId === member.id}
              onChange={(value) => void patch(member, { is_active: value })}
            />
          </div>
        ))}
      </Card>

      <p className="mt-3 text-[11px] text-stone-400">
        Disabling an account takes effect on its next request — tokens are
        re-checked against the database, so a disabled cook cannot keep using an
        old 15-minute token.
      </p>
    </div>
  );
}
