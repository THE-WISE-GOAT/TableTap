import { useCallback, useEffect, useState } from "react";
import { applyBranding } from "../../lib/branding";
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
  primary: string;
  accent: string;
  logoUrl: string;
  receiptHeader: string;
  receiptFooter: string;
  productCode: string;
  esewaSecret: string;
  khaltiSecret: string;
};

const EMPTY: FormState = {
  vat: "",
  service: "",
  primary: "#c2410c",
  accent: "#0f766e",
  logoUrl: "",
  receiptHeader: "",
  receiptFooter: "",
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
        primary: result.primary_color,
        accent: result.accent_color,
        logoUrl: result.logo_url ?? "",
        receiptHeader: result.receipt_header ?? "",
        receiptFooter: result.receipt_footer ?? "",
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

  // Live preview: the open console re-skins as the owner edits the colours.
  // Leaving the screen restores the last saved palette.
  useEffect(() => {
    applyBranding({ primary_color: form.primary, accent_color: form.accent });
    return () =>
      applyBranding({
        primary_color: settings?.primary_color,
        accent_color: settings?.accent_color,
      });
  }, [form.primary, form.accent, settings?.primary_color, settings?.accent_color]);

  async function save() {
    setBusy(true);
    setError(null);
    setMessage(null);
    try {
      const result = await updateSettings(token, slug, {
        vat_percent: form.vat.trim(),
        service_charge_percent: form.service.trim(),
        primary_color: form.primary.trim(),
        accent_color: form.accent.trim(),
        logo_url: form.logoUrl.trim(),
        receipt_header: form.receiptHeader.trim(),
        receipt_footer: form.receiptFooter.trim(),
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
        primary: result.primary_color,
        accent: result.accent_color,
        logoUrl: result.logo_url ?? "",
        receiptHeader: result.receipt_header ?? "",
        receiptFooter: result.receipt_footer ?? "",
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
        <Card className="p-4 lg:col-span-2">
          <h2 className="text-sm font-bold text-stone-900">Branding & receipt</h2>
          <p className="mt-0.5 text-[12px] text-stone-500">
            The starter pack fills these in. Change them any time; they apply to
            the customer app and printed bills.
          </p>

          <div className="mt-3 grid gap-3 sm:grid-cols-[1fr_1fr_1fr]">
            <Field label="Primary colour">
              <div className="flex items-center gap-2">
                <span
                  aria-hidden
                  className="h-9 w-9 shrink-0 rounded-lg border border-stone-200"
                  style={{ backgroundColor: form.primary }}
                />
                <input
                  value={form.primary}
                  onChange={(event) =>
                    setForm((current) => ({
                      ...current,
                      primary: event.target.value,
                    }))
                  }
                  className={inputClass}
                  pattern="#[0-9a-fA-F]{6}"
                  placeholder="#c2410c"
                  maxLength={7}
                />
              </div>
            </Field>
            <Field label="Accent colour">
              <div className="flex items-center gap-2">
                <span
                  aria-hidden
                  className="h-9 w-9 shrink-0 rounded-lg border border-stone-200"
                  style={{ backgroundColor: form.accent }}
                />
                <input
                  value={form.accent}
                  onChange={(event) =>
                    setForm((current) => ({
                      ...current,
                      accent: event.target.value,
                    }))
                  }
                  className={inputClass}
                  pattern="#[0-9a-fA-F]{6}"
                  placeholder="#0f766e"
                  maxLength={7}
                />
              </div>
            </Field>
            <Field
              label="Logo URL"
              hint="Leave blank to show the restaurant initials."
            >
              <input
                value={form.logoUrl}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    logoUrl: event.target.value,
                  }))
                }
                className={inputClass}
                placeholder="/media/logo.webp"
              />
            </Field>
            <Field label="Receipt header">
              <input
                value={form.receiptHeader}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    receiptHeader: event.target.value,
                  }))
                }
                className={inputClass}
                maxLength={160}
                placeholder="Fast food, fast service."
              />
            </Field>
            <Field label="Receipt footer">
              <input
                value={form.receiptFooter}
                onChange={(event) =>
                  setForm((current) => ({
                    ...current,
                    receiptFooter: event.target.value,
                  }))
                }
                className={inputClass}
                maxLength={240}
                placeholder="Thank you. Please visit again."
              />
            </Field>
            <div className="flex items-end">
              <div className="w-full rounded-xl border border-stone-200 p-2 text-center dark:border-stone-700">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-stone-400">
                  Brand preview
                </p>
                <span
                  className="mx-auto mt-1 flex h-9 w-9 items-center justify-center rounded-lg text-xs font-black text-white"
                  style={{ backgroundColor: form.primary }}
                >
                  {(settings?.name ?? "TT")
                    .split(" ")
                    .filter(Boolean)
                    .slice(0, 2)
                    .map((word) => word[0])
                    .join("")
                    .toUpperCase() || "TT"}
                </span>
                <p
                  className="mt-1 truncate text-sm font-bold"
                  style={{ color: form.primary }}
                >
                  {settings?.name ?? "Restaurant"}
                </p>
                <p className="truncate text-[11px]" style={{ color: form.accent }}>
                  {form.receiptHeader || "Receipt header"}
                </p>
              </div>
            </div>
          </div>

          <div className="mt-4 rounded-xl border border-stone-200 bg-stone-50 p-3 dark:border-stone-700 dark:bg-stone-800/40">
            <div className="flex items-center justify-between">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-stone-500">
                Receipt preview
              </p>
              <div className="flex gap-1.5">
                {[
                  { primary: "#c2410c", accent: "#0f766e" },
                  { primary: "#b91c1c", accent: "#f59e0b" },
                  { primary: "#1d4ed8", accent: "#0891b2" },
                  { primary: "#4d7c0f", accent: "#a16207" },
                  { primary: "#6d28d9", accent: "#db2777" },
                ].map((preset) => (
                  <button
                    key={preset.primary}
                    type="button"
                    title={`Use ${preset.primary}`}
                    aria-label={`Use theme ${preset.primary}`}
                    onClick={() =>
                      setForm((current) => ({
                        ...current,
                        primary: preset.primary,
                        accent: preset.accent,
                      }))
                    }
                    className="h-5 w-5 rounded-full border-2 border-white shadow ring-1 ring-stone-300 dark:border-stone-900 dark:ring-stone-600"
                    style={{ backgroundColor: preset.primary }}
                  />
                ))}
              </div>
            </div>

            <div className="mx-auto mt-2 max-w-[260px] rounded-lg bg-white px-3 py-3 font-mono text-[11px] leading-relaxed text-stone-700 shadow-sm dark:bg-stone-900 dark:text-stone-300">
              <p
                className="text-center text-[11px] font-bold uppercase tracking-[0.18em]"
                style={{ color: form.primary }}
              >
                {form.receiptHeader || "Your receipt header"}
              </p>
              <p className="mt-1 text-center text-[12px] font-bold text-stone-900 dark:text-stone-100">
                {settings?.name ?? "Restaurant name"}
              </p>
              <p className="text-center text-[10px] text-stone-400">
                Table 05 · Server: Puja
              </p>
              <div className="my-2 border-t border-dashed border-stone-300 dark:border-stone-700" />
              <div className="flex justify-between gap-2">
                <span>2× Chicken Thakali Set</span>
                <span>1,040.00</span>
              </div>
              <div className="flex justify-between gap-2">
                <span>1× Masala Chiya</span>
                <span>80.00</span>
              </div>
              <div className="my-2 border-t border-dashed border-stone-300 dark:border-stone-700" />
              <div className="flex justify-between">
                <span>Subtotal</span>
                <span>1,120.00</span>
              </div>
              <div className="flex justify-between">
                <span>Service {form.service || "0"}%</span>
                <span>{(1120 * (Number(form.service) || 0) / 100).toFixed(2)}</span>
              </div>
              <div className="flex justify-between">
                <span>VAT {form.vat || "0"}%</span>
                <span>
                  {(
                    (1120 + (1120 * (Number(form.service) || 0)) / 100) *
                    ((Number(form.vat) || 0) / 100)
                  ).toFixed(2)}
                </span>
              </div>
              <div
                className="mt-1 flex justify-between border-t border-stone-300 pt-1 text-[12px] font-bold dark:border-stone-600"
                style={{ color: form.primary }}
              >
                <span>Total</span>
                <span>
                  {(
                    1120 +
                    (1120 * (Number(form.service) || 0)) / 100 +
                    (1120 + (1120 * (Number(form.service) || 0)) / 100) *
                      ((Number(form.vat) || 0) / 100)
                  ).toFixed(2)}
                </span>
              </div>
              <p className="mt-2 text-center text-[10px] text-stone-400">
                {form.receiptFooter || "Thank you. Please visit again."}
              </p>
            </div>
          </div>

          <Button
            className="mt-3 w-full sm:w-auto"
            loading={busy}
            onClick={() => void save()}
          >
            Save settings
          </Button>
        </Card>

        <Card className="p-4">
          <h2 className="text-sm font-bold text-stone-900">Tax & service</h2>
          <p className="mt-0.5 text-[12px] text-stone-500">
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
          <p className="mt-2 text-[11px] leading-relaxed text-stone-400">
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
          <p className="mt-0.5 text-[12px] text-stone-500">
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

      <Card className="mt-4 border-amber-200 bg-amber-50 p-4 text-[12px] leading-relaxed text-amber-900">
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
