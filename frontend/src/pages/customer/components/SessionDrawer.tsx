import { useCallback, useEffect, useRef, useState } from "react";
import {
  createBill,
  fetchSessionTracker,
  NetworkError,
  startEsewa,
  startKhalti,
  type SessionTracker,
} from "../../../lib/api";
import { formatNpr } from "../../../lib/money";
import { translate, type Lang, type StringKey } from "../../../lib/i18n";
import { idbGet, idbPut } from "../../../lib/idb";
import { rememberPendingPayment } from "../../../lib/pendingPayment";
import { useCartStore } from "../../../store/cart";
import { useSessionStore } from "../../../store/session";
import { Sheet } from "./Sheet";

type SessionDrawerProps = {
  open: boolean;
  onClose: () => void;
  sessionId: string | null;
  lang: Lang;
};

type CachedTracker = { tracker: SessionTracker; cachedAt: number };

const STATUS_KEYS: Record<string, StringKey> = {
  PENDING: "statusPending",
  ACCEPTED: "statusAccepted",
  PREPARING: "statusPreparing",
  READY: "statusReady",
  SERVED: "statusServed",
  CANCELLED: "statusCancelled",
};

const STATUS_WEIGHT: Record<string, number> = {
  PENDING: 0.15,
  ACCEPTED: 0.35,
  PREPARING: 0.65,
  READY: 0.9,
  SERVED: 1,
};

const STATUS_TONE: Record<string, string> = {
  PENDING: "bg-stone-100 text-stone-600",
  ACCEPTED: "bg-sky-50 text-sky-700",
  PREPARING: "bg-amber-50 text-amber-800",
  READY: "bg-emerald-50 text-emerald-700",
  SERVED: "bg-emerald-600 text-white",
  CANCELLED: "bg-red-50 text-red-700",
};

const METHOD_LABELS: Record<string, { en: string; ne: string }> = {
  ESEWA: { en: "eSewa", ne: "eSewa" },
  KHALTI: { en: "Khalti", ne: "Khalti" },
  CASH_COUNTER: { en: "Cash at counter", ne: "काउन्टरमा नगद" },
  CASH: { en: "Cash", ne: "नगद" },
};

function submitEsewaForm(action: string, fields: Record<string, string>) {
  const form = document.createElement("form");
  form.method = "POST";
  form.action = action;
  form.style.display = "none";
  for (const [name, value] of Object.entries(fields)) {
    const input = document.createElement("input");
    input.type = "hidden";
    input.name = name;
    input.value = value;
    form.appendChild(input);
  }
  document.body.appendChild(form);
  form.submit();
}

export function SessionDrawer({ open, onClose, sessionId, lang }: SessionDrawerProps) {
  const [tracker, setTracker] = useState<SessionTracker | null>(null);
  const [status, setStatus] = useState<"idle" | "loading" | "ready" | "error">("idle");
  const [error, setError] = useState<string | null>(null);
  const [offline, setOffline] = useState(false);
  const [busy, setBusy] = useState<"esewa" | "khalti" | "counter" | null>(null);
  const [actionError, setActionError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const completedRef = useRef(false);
  const closeRef = useRef(onClose);

  const t = (key: StringKey) => translate(lang, key);

  useEffect(() => {
    completedRef.current = false;
  }, [sessionId]);

  useEffect(() => {
    closeRef.current = onClose;
  }, [onClose]);

  // A served takeaway is finished. Clear the stored session so the pickup does
  // not stay "active" in the banner or the bottom bar, then close politely.
  useEffect(() => {
    if (!tracker || tracker.mode !== "takeaway") return;
    const finished =
      tracker.orders.length > 0 &&
      tracker.orders.every(
        (order) => order.status === "SERVED" || order.status === "CANCELLED",
      );
    if (!finished) return;

    useSessionStore.getState().clear();
    if (completedRef.current) return;
    completedRef.current = true;
    setNotice(translate(lang, "orderComplete"));
    const timer = window.setTimeout(() => closeRef.current(), 2600);
    return () => window.clearTimeout(timer);
  }, [tracker, lang]);

  const load = useCallback(
    async (quiet = false) => {
      if (!sessionId) return;
      if (!quiet) setStatus((current) => (current === "idle" ? "loading" : current));

      try {
        const data = await fetchSessionTracker(sessionId);
        setTracker(data);
        setStatus("ready");
        setOffline(false);
        setError(null);
        if (data.bill?.status === "COMPLETED") {
          // Paid: the visit is over. Drop the stored session and any unsent
          // items, so a later scan of the same table cannot resume this
          // diner's bill or hand the next diner a leftover cart.
          useSessionStore.getState().clear();
          useCartStore.getState().clear();
        }
        void idbPut("sessions", sessionId, {
          tracker: data,
          cachedAt: Date.now(),
        } satisfies CachedTracker);
      } catch (loadError) {
        if (loadError instanceof NetworkError) {
          const cached = await idbGet<CachedTracker>("sessions", sessionId);
          if (cached) {
            setTracker(cached.tracker);
            setStatus("ready");
            setOffline(true);
            return;
          }
        }
        setStatus("error");
        setError(
          loadError instanceof Error
            ? loadError.message
            : "The order status could not be loaded.",
        );
      }
    },
    [sessionId],
  );

  useEffect(() => {
    if (!open || !sessionId) return;
    setTracker(null);
    setStatus("loading");
    setError(null);
    setActionError(null);
    setNotice(null);
    void load();

    const interval = window.setInterval(() => void load(true), 7000);
    const onOnline = () => void load(true);
    const onFocus = () => void load(true);
    window.addEventListener("online", onOnline);
    window.addEventListener("focus", onFocus);
    return () => {
      window.clearInterval(interval);
      window.removeEventListener("online", onOnline);
      window.removeEventListener("focus", onFocus);
    };
  }, [open, sessionId, load]);

  const orders = tracker?.orders ?? [];
  const liveOrders = orders.filter((order) => order.status !== "CANCELLED");
  const progress =
    liveOrders.length === 0
      ? 0
      : Math.round(
          (liveOrders.reduce(
            (sum, order) => sum + (STATUS_WEIGHT[order.status] ?? 0),
            0,
          ) /
            liveOrders.length) *
            100,
        );

  const paid = tracker?.bill?.status === "COMPLETED";
  const totals = tracker?.totals;
  const lines = orders.flatMap((order) =>
    order.lines.map((line) => ({ ...line, status: order.status })),
  );

  const heading =
    tracker?.mode === "takeaway"
      ? t("takeaway")
      : (tracker?.table_label ??
        (tracker?.table_number ? `${t("table")} ${tracker.table_number}` : t("table")));

  const pickupNumber =
    tracker?.mode === "takeaway" ? (orders[0]?.order_number ?? null) : null;

  async function ensureBillId(): Promise<string> {
    if (!sessionId) throw new Error("No session");
    // A settled bill is final: never regenerate (or re-price) it.
    if (tracker?.bill?.status === "COMPLETED") return tracker.bill.id;

    // Always ask the server for the bill, even when one is cached: items added
    // after it was first generated are only on the bill once it is rebuilt.
    // The backend recalculates the money from the session's orders using the
    // rates frozen on the existing bill, so only the items change.
    const bill = await createBill(sessionId);
    setTracker((previous) =>
      previous
        ? {
            ...previous,
            bill: {
              id: bill.id,
              status: bill.status,
              payment_method: bill.payment_method,
              subtotal_npr: bill.subtotal_npr,
              discount_npr: bill.discount_npr,
              service_charge_npr: bill.service_charge_npr,
              vat_npr: bill.vat_npr,
              grand_total_npr: bill.grand_total_npr,
              paid_at: bill.paid_at,
            },
            totals: {
              subtotal_npr: bill.subtotal_npr,
              discount_npr: bill.discount_npr,
              service_charge_npr: bill.service_charge_npr,
              vat_npr: bill.vat_npr,
              grand_total_npr: bill.grand_total_npr,
            },
          }
        : previous,
    );
    return bill.id;
  }

  function paymentErrorText(paymentError: unknown): string {
    if (paymentError instanceof NetworkError) {
      return "You are offline. Reconnect to pay.";
    }
    return paymentError instanceof Error ? paymentError.message : t("paymentError");
  }

  async function payWithEsewa() {
    setBusy("esewa");
    setActionError(null);
    setNotice(null);
    try {
      const billId = await ensureBillId();
      const init = await startEsewa(billId);
      // eSewa's failure redirect can arrive bare; remember the attempt so the
      // return page can still verify it instead of assuming nothing happened.
      rememberPendingPayment({
        billId,
        gateway: "esewa",
        transactionUuid: init.transaction_uuid,
        pidx: null,
        totalAmount: init.total_amount_npr ?? null,
      });
      submitEsewaForm(init.payment_url, init.fields);
    } catch (paymentError) {
      setActionError(paymentErrorText(paymentError));
      setBusy(null);
    }
  }

  async function payWithKhalti() {
    setBusy("khalti");
    setActionError(null);
    setNotice(null);
    try {
      const billId = await ensureBillId();
      const init = await startKhalti(billId);
      rememberPendingPayment({
        billId,
        gateway: "khalti",
        transactionUuid: null,
        pidx: init.pidx,
        totalAmount: null,
      });
      window.location.assign(init.payment_url);
    } catch (paymentError) {
      setActionError(paymentErrorText(paymentError));
      setBusy(null);
    }
  }

  async function payAtCounter() {
    setBusy("counter");
    setActionError(null);
    setNotice(null);
    try {
      await ensureBillId();
      setNotice(t("billRequested"));
      void load(true);
    } catch (paymentError) {
      setActionError(paymentErrorText(paymentError));
    } finally {
      setBusy(null);
    }
  }

  return (
    <Sheet
      open={open}
      onClose={onClose}
      title={heading}
      subtitle={
        pickupNumber
          ? `${t("pickupNumber")} ${pickupNumber}`
          : tracker?.restaurant.name
      }
      footer={
        tracker && lines.length > 0 ? (
          <PaymentFooter
            paid={paid}
            busy={busy}
            offline={offline}
            actionError={actionError}
            notice={notice}
            methodLabel={
              tracker.bill?.payment_method
                ? (METHOD_LABELS[tracker.bill.payment_method]?.[lang] ??
                  tracker.bill.payment_method)
                : null
            }
            onEsewa={() => void payWithEsewa()}
            onKhalti={() => void payWithKhalti()}
            onCounter={() => void payAtCounter()}
            t={t}
          />
        ) : null
      }
    >
      {status === "loading" ? (
        <div className="space-y-3 py-6" aria-busy="true">
          <div className="h-4 w-2/3 animate-pulse rounded bg-stone-100" />
          <div className="h-24 animate-pulse rounded-xl bg-stone-100" />
          <div className="h-40 animate-pulse rounded-xl bg-stone-100" />
        </div>
      ) : null}

      {status === "error" ? (
        <div className="my-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-700">
          <p>{error}</p>
          <button
            type="button"
            onClick={() => void load()}
            className="mt-3 rounded-lg bg-red-600 px-3 py-1.5 text-xs font-semibold text-white"
          >
            {t("retry")}
          </button>
        </div>
      ) : null}

      {tracker && status === "ready" ? (
        <>
          {offline ? (
            <p className="mt-3 rounded-lg bg-stone-100 px-3 py-2 text-[12px] font-medium text-stone-600">
              {t("offlineSession")}
            </p>
          ) : null}

          <section className="mt-4">
            <div className="flex items-baseline justify-between gap-2">
              <h3 className="text-xs font-semibold uppercase tracking-wide text-stone-500">
                {t("kitchenProgress")}
              </h3>
              <span className="text-xs font-semibold text-stone-700">
                {progress >= 100 ? t("statusServed") : `${progress}%`}
              </span>
            </div>
            <div
              className="mt-2 h-2 overflow-hidden rounded-full bg-stone-100"
              role="progressbar"
              aria-valuenow={progress}
              aria-valuemin={0}
              aria-valuemax={100}
              aria-label={t("kitchenProgress")}
            >
              <div
                className="h-full rounded-full bg-gradient-to-r from-brand-500 to-emerald-500 transition-[width] duration-500"
                style={{ width: `${progress}%` }}
              />
            </div>
            <ul className="mt-3 space-y-2">
              {orders.map((order) => (
                <li
                  key={order.id}
                  className="flex items-center justify-between gap-3 rounded-xl border border-stone-200 px-3 py-2"
                >
                  <div className="min-w-0">
                    <p className="text-xs font-semibold text-stone-800">
                      {t("orderNumber")} #{order.order_number}
                    </p>
                    <p className="text-[11px] text-stone-400">
                      {new Date(order.created_at).toLocaleTimeString(
                        lang === "ne" ? "ne-NP" : "en-GB",
                        { hour: "2-digit", minute: "2-digit" },
                      )}
                    </p>
                  </div>
                  <span
                    className={`rounded-full px-2.5 py-1 text-[11px] font-semibold ${
                      STATUS_TONE[order.status] ?? "bg-stone-100 text-stone-600"
                    }`}
                  >
                    {STATUS_KEYS[order.status] ? t(STATUS_KEYS[order.status]) : order.status}
                  </span>
                </li>
              ))}
            </ul>
          </section>

          <section className="mt-5">
            <h3 className="text-xs font-semibold uppercase tracking-wide text-stone-500">
              {t("bill")}
            </h3>
            <ul className="mt-2 divide-y divide-stone-100 rounded-xl border border-stone-200">
              {lines.map((line, index) => (
                <li key={`${line.order_number}-${index}`} className="px-3 py-2.5">
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-sm text-stone-800">
                        <span className="mr-1 font-semibold">{line.quantity}×</span>
                        {lang === "ne" && line.name_ne ? line.name_ne : line.name}
                      </p>
                      {line.modifiers.length > 0 ? (
                        <p className="mt-0.5 text-[11px] text-stone-400">
                          {line.modifiers
                            .map((modifier) => modifier.name)
                            .filter(Boolean)
                            .join(", ")}
                        </p>
                      ) : null}
                      {line.notes ? (
                        <p className="mt-0.5 text-[11px] italic text-stone-400">
                          “{line.notes}”
                        </p>
                      ) : null}
                    </div>
                    <span className="whitespace-nowrap text-sm font-medium text-stone-700">
                      {formatNpr(line.line_total_npr)}
                    </span>
                  </div>
                </li>
              ))}
              {lines.length === 0 ? (
                <li className="px-3 py-4 text-center text-xs text-stone-500">
                  {t("noItems")}
                </li>
              ) : null}
            </ul>

            {totals ? (
              <dl className="mt-3 space-y-1.5 rounded-xl bg-stone-50 px-3 py-3 text-sm">
                <div className="flex justify-between">
                  <dt className="text-stone-500">{t("subtotal")}</dt>
                  <dd className="font-medium text-stone-800">
                    {formatNpr(totals.subtotal_npr)}
                  </dd>
                </div>
                {Number(totals.discount_npr) > 0 ? (
                  <div className="flex justify-between text-emerald-700">
                    <dt>Discount</dt>
                    <dd className="font-medium">−{formatNpr(totals.discount_npr)}</dd>
                  </div>
                ) : null}
                <div className="flex justify-between">
                  <dt className="text-stone-500">{t("serviceCharge")}</dt>
                  <dd className="font-medium text-stone-800">
                    {formatNpr(totals.service_charge_npr)}
                  </dd>
                </div>
                <div className="flex justify-between">
                  <dt className="text-stone-500">{t("vat")}</dt>
                  <dd className="font-medium text-stone-800">
                    {formatNpr(totals.vat_npr)}
                  </dd>
                </div>
                <div className="mt-1 flex justify-between border-t border-stone-200 pt-2 text-base">
                  <dt className="font-semibold text-stone-900">{t("grandTotal")}</dt>
                  <dd className="font-bold text-stone-900">
                    {formatNpr(totals.grand_total_npr)}
                  </dd>
                </div>
              </dl>
            ) : null}

            <p className="mt-2 text-[11px] leading-relaxed text-stone-400">
              {t("billNote")}
            </p>
          </section>
        </>
      ) : null}
    </Sheet>
  );
}

function PaymentFooter({
  paid,
  busy,
  offline,
  actionError,
  notice,
  methodLabel,
  onEsewa,
  onKhalti,
  onCounter,
  t,
}: {
  paid: boolean;
  busy: "esewa" | "khalti" | "counter" | null;
  offline: boolean;
  actionError: string | null;
  notice: string | null;
  methodLabel: string | null;
  onEsewa: () => void;
  onKhalti: () => void;
  onCounter: () => void;
  t: (key: StringKey) => string;
}) {
  if (paid) {
    return (
      <div className="flex items-center gap-2 rounded-xl bg-emerald-50 px-3 py-2.5 text-sm text-emerald-800">
        <span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-600 text-[12px] text-white">
          ✓
        </span>
        <span className="font-semibold">{t("paid")}</span>
        {methodLabel ? <span className="text-emerald-700">· {methodLabel}</span> : null}
      </div>
    );
  }

  return (
    <div className="space-y-2">
      <button
        type="button"
        onClick={onEsewa}
        disabled={offline || busy !== null}
        className="flex w-full items-center justify-center gap-2 rounded-xl bg-[#60bb46] py-2.5 text-sm font-semibold text-white shadow-sm disabled:bg-stone-300"
      >
        {busy === "esewa" ? t("sending") : t("payWithEsewa")}
      </button>
      <div className="grid grid-cols-2 gap-2">
        <button
          type="button"
          onClick={onKhalti}
          disabled={offline || busy !== null}
          className="rounded-xl bg-[#5c2d91] py-2.5 text-sm font-semibold text-white shadow-sm disabled:bg-stone-300"
        >
          {busy === "khalti" ? t("sending") : t("payWithKhalti")}
        </button>
        <button
          type="button"
          onClick={onCounter}
          disabled={busy !== null}
          className="rounded-xl border border-stone-300 bg-white py-2.5 text-sm font-semibold text-stone-700 shadow-sm disabled:opacity-50"
        >
          {busy === "counter" ? t("sending") : t("payAtCounter")}
        </button>
      </div>
      {notice ? (
        <p className="text-center text-[12px] font-medium text-emerald-700">{notice}</p>
      ) : null}
      {actionError ? (
        <p className="text-center text-[12px] font-medium text-red-700">{actionError}</p>
      ) : offline ? (
        <p className="text-center text-[12px] text-amber-700">{t("queuedNotice")}</p>
      ) : (
        <p className="text-center text-[11px] text-stone-400">{t("paymentNote")}</p>
      )}
    </div>
  );
}
