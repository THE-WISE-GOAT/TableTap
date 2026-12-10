import { useCallback, useEffect, useState, type FormEvent } from "react";
import { formatKathmandu } from "../../lib/datetime";
import { PasswordInput } from "../../components/ui/PasswordInput";
import {
  Badge,
  Button,
  Card,
  ErrorNote,
  Field,
  Modal,
  SectionHeader,
  Spinner,
  inputClass,
} from "../staff/ui";
import {
  assignSubscription,
  createRestaurant,
  fetchRestaurants,
  fetchStarterTemplates,
  resetAdminPassword,
  updateRestaurantStatus,
  type StarterTemplate,
  type SuperadminRestaurant,
} from "./superadminApi";
import {
  PLAN_OPTIONS,
  statusLabel,
  statusTone,
  tenantStatus,
} from "./shared";

type AddForm = {
  name: string;
  slug: string;
  address: string;
  phone: string;
  vat: string;
  service: string;
  plan: string;
  template: string;
  admin_name: string;
  admin_email: string;
  admin_password: string;
};

const EMPTY_ADD: AddForm = {
  name: "",
  slug: "",
  address: "",
  phone: "",
  vat: "13.00",
  service: "0.00",
  plan: "1M",
  template: "fast-food",
  admin_name: "",
  admin_email: "",
  admin_password: "",
};

export function RestaurantsView({ token }: { token: string }) {
  const [restaurants, setRestaurants] = useState<SuperadminRestaurant[]>([]);
  const [templates, setTemplates] = useState<StarterTemplate[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);

  const [addOpen, setAddOpen] = useState(false);
  const [addForm, setAddForm] = useState<AddForm>(EMPTY_ADD);
  const [addBusy, setAddBusy] = useState(false);
  const [addError, setAddError] = useState<string | null>(null);

  const [planFor, setPlanFor] = useState<SuperadminRestaurant | null>(null);
  const [planCode, setPlanCode] = useState("1M");
  const [planBusy, setPlanBusy] = useState(false);
  const [planError, setPlanError] = useState<string | null>(null);

  const [passwordFor, setPasswordFor] = useState<SuperadminRestaurant | null>(null);
  const [newPassword, setNewPassword] = useState("");
  const [passwordBusy, setPasswordBusy] = useState(false);
  const [passwordError, setPasswordError] = useState<string | null>(null);

  const selectedTemplate = templates.find(
    (template) => template.code === addForm.template,
  );

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [tenants, packs] = await Promise.all([
        fetchRestaurants(token),
        fetchStarterTemplates(token),
      ]);
      setRestaurants(tenants);
      setTemplates(packs);
      setError(null);
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "Could not load restaurants.",
      );
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  async function addRestaurant(event: FormEvent) {
    event.preventDefault();
    setAddBusy(true);
    setAddError(null);
    try {
      const created = await createRestaurant(token, {
        name: addForm.name.trim(),
        slug: addForm.slug.trim().toLowerCase(),
        address: addForm.address.trim() || null,
        phone: addForm.phone.trim() || null,
        vat_percent: addForm.vat,
        service_charge_percent: addForm.service,
        plan_code: addForm.plan,
        template_code: addForm.template || null,
        admin: {
          full_name: addForm.admin_name.trim(),
          email: addForm.admin_email.trim(),
          password: addForm.admin_password,
        },
      });
      setRestaurants((current) => [...current, created]);
      setMessage(
        `${created.name} created with ${created.admin?.email ?? "its admin"}, a ${addForm.plan} term and the ${addForm.template} starter pack.`,
      );
      setAddOpen(false);
      setAddForm(EMPTY_ADD);
    } catch (createError) {
      setAddError(
        createError instanceof Error
          ? createError.message
          : "The restaurant could not be created.",
      );
    } finally {
      setAddBusy(false);
    }
  }

  async function toggleCutoff(restaurant: SuperadminRestaurant) {
    const suspended = tenantStatus(restaurant) === "SUSPENDED";
    const verb = suspended ? "restore access for" : "cut off access for";
    if (!window.confirm(`Are you sure you want to ${verb} ${restaurant.name}?`)) {
      return;
    }
    setBusyId(restaurant.id);
    setError(null);
    setMessage(null);
    try {
      const updated = await updateRestaurantStatus(token, restaurant.id, {
        manual_cutoff: !suspended,
      });
      setRestaurants((current) =>
        current.map((entry) => (entry.id === updated.id ? updated : entry)),
      );
      setMessage(
        suspended
          ? `${updated.name} access restored.`
          : `${updated.name} is now cut off (read-only).`,
      );
    } catch (cutoffError) {
      setError(
        cutoffError instanceof Error
          ? cutoffError.message
          : "The access switch could not be changed.",
      );
    } finally {
      setBusyId(null);
    }
  }

  async function toggleActive(restaurant: SuperadminRestaurant) {
    const verb = restaurant.is_active ? "deactivate" : "activate";
    if (
      !window.confirm(
        `Are you sure you want to ${verb} ${restaurant.name}? ` +
          (restaurant.is_active
            ? "Its menu and staff screens will stop responding until it is activated again."
            : "Its menu and staff screens will work again immediately."),
      )
    ) {
      return;
    }
    setBusyId(restaurant.id);
    setError(null);
    setMessage(null);
    try {
      const updated = await updateRestaurantStatus(token, restaurant.id, {
        is_active: !restaurant.is_active,
      });
      setRestaurants((current) =>
        current.map((entry) => (entry.id === updated.id ? updated : entry)),
      );
      setMessage(
        updated.is_active
          ? `${updated.name} is active again.`
          : `${updated.name} is deactivated.`,
      );
    } catch (toggleError) {
      setError(
        toggleError instanceof Error
          ? toggleError.message
          : "The restaurant could not be updated.",
      );
    } finally {
      setBusyId(null);
    }
  }

  function openPlan(restaurant: SuperadminRestaurant) {
    setPlanFor(restaurant);
    setPlanCode(restaurant.subscription?.plan_code ?? "1M");
    setPlanError(null);
    setMessage(null);
  }

  async function submitPlan() {
    if (!planFor) return;
    setPlanBusy(true);
    setPlanError(null);
    try {
      await assignSubscription(token, planFor.id, planCode);
      setMessage(
        `${planFor.name} extended on the ${planCode} plan. Access was restored if it had been cut off.`,
      );
      setPlanFor(null);
      await load();
    } catch (planFailure) {
      setPlanError(
        planFailure instanceof Error
          ? planFailure.message
          : "The plan could not be changed.",
      );
    } finally {
      setPlanBusy(false);
    }
  }

  async function submitPassword(event: FormEvent) {
    event.preventDefault();
    if (!passwordFor) return;
    setPasswordBusy(true);
    setPasswordError(null);
    try {
      await resetAdminPassword(token, passwordFor.id, newPassword);
      setMessage(`Admin password reset for ${passwordFor.name}.`);
      setPasswordFor(null);
      setNewPassword("");
    } catch (passwordFailure) {
      setPasswordError(
        passwordFailure instanceof Error
          ? passwordFailure.message
          : "The password could not be reset.",
      );
    } finally {
      setPasswordBusy(false);
    }
  }

  return (
    <div>
      <SectionHeader
        title="Restaurants & hotels"
        hint="Every tenant, its owner login, term and access state."
        actions={
          <>
            <Button size="sm" variant="secondary" onClick={() => void load()}>
              Refresh
            </Button>
            <Button size="sm" onClick={() => setAddOpen(true)}>
              Add Restaurant / Hotel
            </Button>
          </>
        }
      />

      {message ? (
        <p className="mb-3 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">
          {message}
        </p>
      ) : null}
      {error ? (
        <div className="mb-3">
          <ErrorNote message={error} onRetry={() => void load()} />
        </div>
      ) : null}

      {loading && restaurants.length === 0 ? (
        <Spinner label="Loading restaurants…" />
      ) : (
        <Card className="overflow-x-auto">
          <table className="min-w-full text-left text-xs">
            <thead className="border-b border-stone-100 text-[10px] uppercase tracking-wide text-stone-500">
              <tr>
                <th className="px-3 py-2.5 font-semibold">Restaurant</th>
                <th className="px-3 py-2.5 font-semibold">Admin</th>
                <th className="px-3 py-2.5 font-semibold">Plan</th>
                <th className="px-3 py-2.5 font-semibold">Ends</th>
                <th className="px-3 py-2.5 font-semibold">Status</th>
                <th className="px-3 py-2.5 text-right font-semibold">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {restaurants.map((restaurant) => {
                const status = tenantStatus(restaurant);
                const suspended = status === "SUSPENDED";
                return (
                  <tr key={restaurant.id} className="align-top">
                    <td className="px-3 py-3">
                      <p className="font-semibold text-stone-900">{restaurant.name}</p>
                      <p className="mt-0.5 font-mono text-[10px] text-stone-500">
                        {restaurant.slug}
                      </p>
                      {restaurant.address ? (
                        <p className="mt-0.5 max-w-[220px] truncate text-[10px] text-stone-400">
                          {restaurant.address}
                        </p>
                      ) : null}
                    </td>
                    <td className="px-3 py-3">
                      <p className="text-stone-800">
                        {restaurant.admin?.full_name ?? "No admin"}
                      </p>
                      <p className="mt-0.5 text-[10px] text-stone-500">
                        {restaurant.admin?.email ?? "—"}
                      </p>
                    </td>
                    <td className="whitespace-nowrap px-3 py-3">
                      <p className="font-medium text-stone-800">
                        {restaurant.subscription?.plan_name ??
                          restaurant.subscription?.plan_code ??
                          "—"}
                      </p>
                      <p className="mt-0.5 text-[10px] text-stone-500">
                        {restaurant.subscription?.plan_code ?? ""}
                      </p>
                    </td>
                    <td className="whitespace-nowrap px-3 py-3 text-stone-600">
                      {formatKathmandu(restaurant.subscription?.ends_at)}
                    </td>
                    <td className="whitespace-nowrap px-3 py-3">
                      <Badge tone={statusTone(status)}>{statusLabel(status)}</Badge>
                      <div className="mt-1 flex flex-col items-start gap-1">
                        {!restaurant.is_active ? (
                          <Badge tone="danger">DEACTIVATED</Badge>
                        ) : null}
                        {restaurant.starter_template ? (
                          <Badge tone="neutral">{restaurant.starter_template}</Badge>
                        ) : null}
                      </div>
                    </td>
                    <td className="px-3 py-3">
                      <div className="flex flex-wrap justify-end gap-1.5">
                        <Button
                          size="sm"
                          variant={suspended ? "success" : "secondary"}
                          disabled={busyId === restaurant.id}
                          onClick={() => void toggleCutoff(restaurant)}
                        >
                          {suspended ? "Restore access" : "Cutoff access"}
                        </Button>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => openPlan(restaurant)}
                        >
                          Extend / Change plan
                        </Button>
                        <Button
                          size="sm"
                          variant={restaurant.is_active ? "ghost" : "success"}
                          disabled={busyId === restaurant.id}
                          onClick={() => void toggleActive(restaurant)}
                        >
                          {restaurant.is_active ? "Deactivate" : "Activate"}
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => {
                            setPasswordFor(restaurant);
                            setNewPassword("");
                            setPasswordError(null);
                          }}
                        >
                          Reset password
                        </Button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </Card>
      )}

      <Modal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        title="Add Restaurant / Hotel"
        subtitle="Creates the tenant, its owner login and the first paid term in one step."
        wide
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setAddOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" form="add-restaurant-form" loading={addBusy}>
              Create restaurant
            </Button>
          </div>
        }
      >
        <form id="add-restaurant-form" onSubmit={(event) => void addRestaurant(event)} className="space-y-3">
          {addError ? <ErrorNote message={addError} /> : null}
          <div className="grid gap-3 sm:grid-cols-2">
            <Field label="Restaurant name">
              <input
                value={addForm.name}
                onChange={(event) =>
                  setAddForm((current) => ({ ...current, name: event.target.value }))
                }
                className={inputClass}
                required
                maxLength={120}
                placeholder="Pokhara Lakeside Kitchen"
              />
            </Field>
            <Field label="Slug" hint="Lowercase letters, numbers and hyphens.">
              <input
                value={addForm.slug}
                onChange={(event) =>
                  setAddForm((current) => ({ ...current, slug: event.target.value }))
                }
                className={inputClass}
                required
                pattern="[a-z0-9]+(-[a-z0-9]+)*"
                placeholder="pokhara-lakeside"
              />
            </Field>
            <Field label="Address">
              <input
                value={addForm.address}
                onChange={(event) =>
                  setAddForm((current) => ({ ...current, address: event.target.value }))
                }
                className={inputClass}
                placeholder="Lakeside Road, Pokhara"
              />
            </Field>
            <Field label="Phone">
              <input
                value={addForm.phone}
                onChange={(event) =>
                  setAddForm((current) => ({ ...current, phone: event.target.value }))
                }
                className={inputClass}
                placeholder="+977-61-460123"
              />
            </Field>
            <Field label="VAT %">
              <input
                value={addForm.vat}
                onChange={(event) =>
                  setAddForm((current) => ({ ...current, vat: event.target.value }))
                }
                className={inputClass}
                inputMode="decimal"
              />
            </Field>
            <Field label="Service charge %">
              <input
                value={addForm.service}
                onChange={(event) =>
                  setAddForm((current) => ({ ...current, service: event.target.value }))
                }
                className={inputClass}
                inputMode="decimal"
              />
            </Field>
          </div>

          <div className="rounded-xl border border-stone-200 p-3">
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-stone-500">
              Starter template
            </p>
            <Field
              label="Menu pack"
              hint="Tables, menu, add-ons, colours and receipt text are created with the tenant."
            >
              <select
                value={addForm.template}
                onChange={(event) => {
                  const code = event.target.value;
                  const pack = templates.find((entry) => entry.code === code);
                  setAddForm((current) => ({
                    ...current,
                    template: code,
                    vat: pack?.vat_percent ?? current.vat,
                    service: pack?.service_charge_percent ?? current.service,
                  }));
                }}
                className={inputClass}
              >
                {templates.map((pack) => (
                  <option key={pack.code} value={pack.code}>
                    {pack.name}
                  </option>
                ))}
              </select>
            </Field>
            {selectedTemplate ? (
              <div className="mt-2 rounded-lg bg-stone-50 px-3 py-2 text-[11px] leading-relaxed text-stone-600 dark:bg-stone-800/60 dark:text-stone-300">
                <p>{selectedTemplate.description}</p>
                <p className="mt-1 font-medium">
                  {selectedTemplate.tables} tables and counter ·{" "}
                  {selectedTemplate.categories} categories ·{" "}
                  {selectedTemplate.items} dishes · {selectedTemplate.groups}{" "}
                  add-on groups · VAT {selectedTemplate.vat_percent}% · service{" "}
                  {selectedTemplate.service_charge_percent}%
                </p>
              </div>
            ) : null}
          </div>

          <div className="rounded-xl border border-stone-200 p-3">
            <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-stone-500">
              Owner login
            </p>
            <div className="grid gap-3 sm:grid-cols-2">
              <Field label="Full name">
                <input
                  value={addForm.admin_name}
                  onChange={(event) =>
                    setAddForm((current) => ({
                      ...current,
                      admin_name: event.target.value,
                    }))
                  }
                  className={inputClass}
                  required
                  maxLength={120}
                  placeholder="Sita Gurung"
                />
              </Field>
              <Field label="Email">
                <input
                  type="email"
                  value={addForm.admin_email}
                  onChange={(event) =>
                    setAddForm((current) => ({
                      ...current,
                      admin_email: event.target.value,
                    }))
                  }
                  className={inputClass}
                  required
                  autoCapitalize="none"
                  placeholder="owner@restaurant.com"
                />
              </Field>
              <Field label="Temporary password" hint="At least 8 characters.">
                <PasswordInput
                  value={addForm.admin_password}
                  onChange={(event) =>
                    setAddForm((current) => ({
                      ...current,
                      admin_password: event.target.value,
                    }))
                  }
                  className={inputClass}
                  minLength={8}
                  required
                  autoComplete="new-password"
                />
              </Field>
              <Field label="Initial subscription tier">
                <select
                  value={addForm.plan}
                  onChange={(event) =>
                    setAddForm((current) => ({ ...current, plan: event.target.value }))
                  }
                  className={inputClass}
                >
                  {PLAN_OPTIONS.map((plan) => (
                    <option key={plan.code} value={plan.code}>
                      {plan.label} — NPR {plan.price.toLocaleString("en-NP")}
                    </option>
                  ))}
                </select>
              </Field>
            </div>
          </div>
        </form>
      </Modal>

      <Modal
        open={planFor !== null}
        onClose={() => setPlanFor(null)}
        title="Extend / change plan"
        subtitle={planFor ? `${planFor.name} — adds a full term to the current end date.` : undefined}
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setPlanFor(null)}>
              Cancel
            </Button>
            <Button loading={planBusy} onClick={() => void submitPlan()}>
              Apply plan
            </Button>
          </div>
        }
      >
        {planError ? <div className="mb-3"><ErrorNote message={planError} /></div> : null}
        <Field label="Plan">
          <select
            value={planCode}
            onChange={(event) => setPlanCode(event.target.value)}
            className={inputClass}
          >
            {PLAN_OPTIONS.map((plan) => (
              <option key={plan.code} value={plan.code}>
                {plan.label} — NPR {plan.price.toLocaleString("en-NP")}
              </option>
            ))}
          </select>
        </Field>
        <p className="mt-3 text-[11px] text-stone-500">
          This is a comped/offline assignment: no saas_payment row is created.
          Extending also clears a manual cutoff.
        </p>
      </Modal>

      <Modal
        open={passwordFor !== null}
        onClose={() => setPasswordFor(null)}
        title="Reset admin password"
        subtitle={passwordFor ? passwordFor.admin?.email ?? passwordFor.name : undefined}
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setPasswordFor(null)}>
              Cancel
            </Button>
            <Button
              type="submit"
              form="reset-password-form"
              loading={passwordBusy}
              disabled={newPassword.length < 8}
            >
              Reset password
            </Button>
          </div>
        }
      >
        <form id="reset-password-form" onSubmit={(event) => void submitPassword(event)}>
          {passwordError ? (
            <div className="mb-3">
              <ErrorNote message={passwordError} />
            </div>
          ) : null}
          <Field label="New password" hint="At least 8 characters; share it in person.">
            <PasswordInput
              value={newPassword}
              onChange={(event) => setNewPassword(event.target.value)}
              className={inputClass}
              minLength={8}
              required
              autoComplete="new-password"
            />
          </Field>
        </form>
      </Modal>
    </div>
  );
}
