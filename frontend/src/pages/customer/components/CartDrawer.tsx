import { useRef, useState } from "react";
import {
  NetworkError,
  submitOrder,
  subscriptionBlock,
  type OrderPayload,
} from "../../../lib/api";
import { formatPaisa } from "../../../lib/money";
import { translate, type Lang } from "../../../lib/i18n";
import { cartTotalPaisa, useCartStore } from "../../../store/cart";
import { useSessionStore } from "../../../store/session";
import { useOutboxStore } from "../../../store/outbox";
import { useMenuStore } from "../../../store/menu";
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

/**
 * A UUID for one cart submission. The same key is reused when the cart is
 * retried (timeout, offline queue) so the server can dedupe the attempt.
 */
function makeIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  const bytes = new Uint8Array(16);
  if (typeof crypto !== "undefined" && crypto.getRandomValues) {
    crypto.getRandomValues(bytes);
  } else {
    for (let index = 0; index < bytes.length; index += 1) {
      bytes[index] = Math.floor(Math.random() * 256);
    }
  }
  bytes[6] = (bytes[6] & 0x0f) | 0x40;
  bytes[8] = (bytes[8] & 0x3f) | 0x80;
  const hex = Array.from(bytes, (byte) =>
    byte.toString(16).padStart(2, "0"),
  ).join("");
  return `${hex.slice(0, 8)}-${hex.slice(8, 12)}-${hex.slice(12, 16)}-${hex.slice(16, 20)}-${hex.slice(20)}`;
}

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
  const setBlocked = useMenuStore((state) => state.setBlocked);

  const online = useOnlineStatus();
  const [customerName, setCustomerName] = useState("");
  const [customerPhone, setCustomerPhone] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const t = (key: Parameters<typeof translate>[1]) => translate(lang, key);
  // The key follows the exact payload: an unchanged cart retried after a
  // timeout keeps the same key, while an edited cart starts a new attempt.
  const submission = useRef<{ signature: string; key: string } | null>(null);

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

    const signature = JSON.stringify(payload);
    if (submission.current?.signature !== signature) {
      submission.current = { signature, key: makeIdempotencyKey() };
    }
    payload.idempotency_key = submission.current.key;

    // The cart may only be cleared once the order is somewhere durable: in the
    // outbox (IndexedDB) or accepted by the server.
    const queueOrder = async (): Promise<boolean> => {
      try {
        await enqueue(slug, payload);
        return true;
      } catch {
        // Private browsing or a full quota: keep the items so the diner can
        // retry without re-picking everything.
        setError(t("saveOrderFailed"));
        return false;
      }
    };

    try {
      if (!online) {
        if (!(await queueOrder())) return;
        submission.current = null;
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
      submission.current = null;
      clear();
      onSent(result.session_id);
    } catch (sendError) {
      if (sendError instanceof NetworkError) {
        if (!(await queueOrder())) return;
        submission.current = null;
        clear();
        onSent(null);
      } else {
        // The restaurant's subscription lapsed mid-visit: show the polite
        // paused screen instead of a generic send failure.
        const block = subscriptionBlock(sendError);
        if (block) {
          setBlocked(block);
          onClose();
          return;
        }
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
