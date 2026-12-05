import { useCallback, useEffect, useState } from "react";
import {
  fetchSettings,
  updateSettings,
  type RestaurantSettings,
} from "../staff/staffApi";
import {
  Badge,
  Button,
  Card,
  ErrorNote,
  Field,
  SectionHeader,
  Spinner,
  inputClass,
} from "../staff/ui";

type FormState = {
  vat: string;
  service: string;
  productCode: string;
  esewaSecret: string;
  khaltiSecret: string;
};

const EMPTY: FormState = {
  vat: "",
  service: "",
  productCode: "",
  esewaSecret: "",
  khaltiSecret: "",
};

export function SettingsView({ token, slug }: { token: string; slug: string }) {
  const [settings, setSettings] = useState<RestaurantSettings | null>(null);
  const [form, setForm] = useState<FormState>(EMPTY);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const result = await fetchSettings(token, slug);
      setSettings(result);
      setForm({
        vat: result.vat_percent,
        service: result.service_charge_percent,
        productCode: result.esewa_product_code ?? "",
        esewaSecret: "",
        khaltiSecret: "",
      });
      setError(null);
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "Could not load settings.",
      );
    } finally {
      setLoading(false);
    }
  }, [token, slug]);

  useEffect(() => {
    void load();
  }, [load]);

  async function save() {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const result = await updateSettings(token, slug, {
        vat_percent: form.vat.trim(),
        service_charge_percent: form.service.trim(),
        esewa_product_code: form.productCode.trim(),
        ...(form.esewaSecret.trim()
          ? { esewa_secret_key: form.esewaSecret.trim() }
          : {}),
        ...(form.khaltiSecret.trim()
          ? { khalti_secret_key: form.khaltiSecret.trim() }
          : {}),
      });
      setSettings(result);
      setForm((current) => ({
        ...current,
        vat: result.vat_percent,
        service: result.service_charge_percent,
        productCode: result.esewa_product_code ?? "",
        esewaSecret: "",
        khaltiSecret: "",
      }));
      setMessage("Settings saved. New bills use these rates immediately.");
    } catch (saveError) {
      setError(
        saveError instanceof Error ? saveError.message : "Settings were not saved.",
      );
    } finally {
      setBusy(false);
    }
  }

  if (loading && !settings) {
    return <Spinner label="Loading settings…" />;
  }

  return (
    <div>
      <SectionHeader
        title="Restaurant settings"
        hint="Tax rates and payment credentials for this tenant."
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

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-4">
          <h2 className="text-sm font-bold text-stone-900">Tax & service</h2>
          <p className="mt-0.5 text-[11px] text-stone-500">
            Applied to every bill at generation time. Existing bills never change.
          </p>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            <Field label="VAT %">
              <input
                value={form.vat}
                onChange={(event) =>
                  setForm((current) => ({ ...current, vat: event.target.value }))
                }
                inputMode="decimal"
                className={inputClass}
              />
            </Field>
            <Field label="Service charge %">
              <input
                value={form.service}
                onChange={(event) =>
                  setForm((current) => ({ ...current, service: event.target.value }))
                }
                inputMode="decimal"
                className={inputClass}
              />
            </Field>
          </div>
          <p className="mt-2 text-[10px] leading-relaxed text-stone-400">
            Nepal's standard VAT is 13%. Service charge is pooled and not part of
            the VAT base; the bill computes VAT on subtotal − discount + service.
          </p>
        </Card>

        <Card className="p-4">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-bold text-stone-900">Payment gateways</h2>
            <div className="flex gap-1">
              <Badge tone={settings?.esewa_env === "live" ? "success" : "warn"}>
                eSewa {settings?.esewa_env}
              </Badge>
              <Badge tone={settings?.khalti_env === "live" ? "success" : "warn"}>
                Khalti {settings?.khalti_env}
              </Badge>
            </div>
          </div>
          <p className="mt-0.5 text-[11px] text-stone-500">
            Keys are stored per restaurant and never returned by the API. Leave a
            secret blank to keep the current one.
          </p>

          <div className="mt-3 space-y-3">
            <Field label="eSewa product code" hint="EPAYTEST in sandbox">
              <input
                value={form.productCode}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    productCode: event.target.value,
                  }))
                }
                className={inputClass}
                placeholder="EPAYTEST"
              />
            </Field>
            <Field label="eSewa secret key">
              <input
                type="password"
                value={form.esewaSecret}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    esewaSecret: event.target.value,
                  }))
                }
                className={inputClass}
                placeholder={
                  settings?.esewa_secret_key_set ? "•••••••• (set)" : "Not set"
                }
                autoComplete="new-password"
              />
            </Field>
            <Field label="Khalti secret key">
              <input
                type="password"
                value={form.khaltiSecret}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    khaltiSecret: event.target.value,
                  }))
                }
                className={inputClass}
                placeholder={
                  settings?.khalti_secret_key_set ? "•••••••• (set)" : "Not set"
                }
                autoComplete="new-password"
              />
            </Field>
          </div>

          <Button className="mt-3 w-full" loading={busy} onClick={() => void save()}>
            Save settings
          </Button>
        </Card>
      </div>

      <Card className="mt-4 border-amber-200 bg-amber-50 p-4 text-[11px] leading-relaxed text-amber-900">
        <p className="font-semibold">Sandbox vs live</p>
        <p className="mt-1">
          Which gateway environment is in use is a platform-level setting
          (currently eSewa <strong>{settings?.esewa_env}</strong>, Khalti{" "}
          <strong>{settings?.khalti_env}</strong>). Do not paste production keys
          on a staging server, and never put them in the frontend bundle: they are
          only used server-to-server.
        </p>
      </Card>
    </div>
  );
}
