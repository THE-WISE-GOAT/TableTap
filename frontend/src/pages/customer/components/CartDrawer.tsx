import { useState } from "react";
import {
  NetworkError,
  submitOrder,
  type OrderPayload,
} from "../../../lib/api";
import { formatPaisa } from "../../../lib/money";
import { translate, type Lang } from "../../../lib/i18n";
import { cartTotalPaisa, useCartStore } from "../../../store/cart";
import { useSessionStore } from "../../../store/session";
import { useOutboxStore } from "../../../store/outbox";
import { useOnlineStatus } from "../useOnlineStatus";
import { Sheet } from "./Sheet";

type CartDrawerProps = {
  open: boolean;
  onClose: () => void;
  slug: string;
  mode: "dine_in" | "takeaway";
  tableToken: string | null;
  lang: Lang;
  onSent: (sessionId: string | null) => void;
};

export function CartDrawer({
  open,
  onClose,
  slug,
  mode,
  tableToken,
  lang,
  onSent,
}: CartDrawerProps) {
  const lines = useCartStore((state) => state.lines);
  const remove = useCartStore((state) => state.remove);
  const clear = useCartStore((state) => state.clear);
  const setActive = useSessionStore((state) => state.setActive);
  const enqueue = useOutboxStore((state) => state.enqueue);

  const online = useOnlineStatus();
  const [customerName, setCustomerName] = useState("");
  const [customerPhone, setCustomerPhone] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const t = (key: Parameters<typeof translate>[1]) => translate(lang, key);

  const totalPaisa = cartTotalPaisa(lines);

  async function send() {
    if (lines.length === 0 || busy) return;
    setBusy(true);
    setError(null);

    const payload: OrderPayload = {
      mode,
      table_token: mode === "dine_in" ? tableToken : null,
      customer_name: customerName.trim() || null,
      customer_phone: customerPhone.trim() || null,
      items: lines.map((line) => ({
        menu_item_id: line.menuItemId,
        quantity: line.quantity,
        modifier_option_ids: line.optionIds,
        spice: line.spice,
        notes: line.notes,
      })),
    };

    try {
      if (!online) {
        await enqueue(slug, payload);
        clear();
        onSent(null);
        return;
      }

      const result = await submitOrder(slug, payload);
      setActive({
        id: result.session_id,
        slug,
        mode,
        tableToken,
        createdAt: Date.now(),
      });
      clear();
      onSent(result.session_id);
    } catch (sendError) {
      if (sendError instanceof NetworkError) {
        await enqueue(slug, payload);
        clear();
        onSent(null);
      } else {
        setError(
          sendError instanceof Error
            ? sendError.message
            : "The order could not be sent. Please try again.",
        );
      }
    } finally {
      setBusy(false);
    }
  }

  return (
    <Sheet
      open={open}
      onClose={onClose}
      title={t("yourOrder")}
      subtitle={`${lines.reduce((sum, line) => sum + line.quantity, 0)} ${t("items")}`}
      footer={
        <div className="space-y-2">
          <div className="flex items-center justify-between text-sm">
            <span className="text-stone-500">{t("total")}</span>
            <span className="text-lg font-bold text-stone-900">{formatPaisa(totalPaisa)}</span>
          </div>
          <button
            type="button"
            onClick={() => void send()}
            disabled={lines.length === 0 || busy}
            className="w-full rounded-xl bg-brand-600 py-3 text-sm font-semibold text-white shadow-sm disabled:bg-stone-300"
          >
            {busy ? t("sending") : online ? t("sendToKitchen") : t("offlineQueued")}
          </button>
          {!online ? (
            <p className="text-center text-[11px] text-amber-700">{t("queuedNotice")}</p>
          ) : null}
          {error ? (
            <p className="text-center text-[11px] font-medium text-red-700">{error}</p>
          ) : null}
        </div>
      }
    >
      {lines.length === 0 ? (
        <p className="py-10 text-center text-sm text-stone-500">{t("emptyCart")}</p>
      ) : (
        <ul className="divide-y divide-stone-100">
          {lines.map((line) => (
            <li key={line.key} className="flex items-start gap-3 py-3">
              <div className="min-w-0 flex-1">
                <div className="flex items-baseline justify-between gap-2">
                  <p className="truncate text-sm font-medium text-stone-900">
                    {lang === "ne" && line.nameNe ? line.nameNe : line.name}
                  </p>
                  <p className="whitespace-nowrap text-sm font-semibold text-stone-800">
                    {formatPaisa(line.unitPaisa * line.quantity)}
                  </p>
                </div>
                <p className="mt-0.5 text-[11px] text-stone-500">
                  {line.quantity} × {formatPaisa(line.unitPaisa)}
                  {line.optionLabels.length > 0 ? ` · ${line.optionLabels.join(", ")}` : ""}
                </p>
                {line.notes ? (
                  <p className="mt-1 text-[11px] italic text-stone-400">“{line.notes}”</p>
                ) : null}
              </div>
              <button
                type="button"
                onClick={() => remove(line.key)}
                className="rounded-full p-1.5 text-stone-400 hover:bg-stone-100 hover:text-red-600"
                aria-label={`Remove ${line.name}`}
              >
                <svg viewBox="0 0 20 20" className="h-4 w-4" fill="none" aria-hidden="true">
                  <path
                    d="M4 6h12M8 6V4.5h4V6m-6.5 0 .7 9.5h7.6L14.5 6"
                    stroke="currentColor"
                    strokeWidth="1.4"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              </button>
            </li>
          ))}
        </ul>
      )}

      {mode === "takeaway" ? (
        <section className="mt-4 space-y-2 rounded-xl bg-stone-50 p-3">
          <p className="text-[11px] font-semibold uppercase tracking-wide text-stone-500">
            {t("takeaway")}
          </p>
          <input
            value={customerName}
            onChange={(event) => setCustomerName(event.target.value.slice(0, 120))}
            placeholder="Name (optional)"
            aria-label="Name"
            className="w-full rounded-lg border border-stone-200 bg-white px-3 py-2 text-sm outline-none focus:border-brand-500"
          />
          <input
            value={customerPhone}
            onChange={(event) => setCustomerPhone(event.target.value.slice(0, 24))}
            inputMode="tel"
            placeholder="Phone (optional)"
            aria-label="Phone"
            className="w-full rounded-lg border border-stone-200 bg-white px-3 py-2 text-sm outline-none focus:border-brand-500"
          />
        </section>
      ) : null}
    </Sheet>
  );
}
