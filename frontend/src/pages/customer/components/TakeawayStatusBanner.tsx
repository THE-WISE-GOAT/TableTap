import { useCallback, useEffect, useRef, useState } from "react";
import {
  fetchSessionTracker,
  NetworkError,
  type SessionTracker,
} from "../../../lib/api";
import {
  playReadyChime,
  showReadyNotification,
  unlockAlerts,
} from "../../../lib/alerts";
import { translate, type Lang } from "../../../lib/i18n";
import { formatNpr } from "../../../lib/money";
import { useSessionStore } from "../../../store/session";

type TakeawayStatusBannerProps = {
  sessionId: string | null;
  lang: Lang;
  onOpen: () => void;
};

const READY_POLL_MS = 5000;

/**
 * Watches the diner's takeaway order while they browse the menu.
 *
 * As soon as the kitchen marks any order READY it shows a banner, plays a
 * chime and sends a browser notification when allowed. Once the counter serves
 * the order, the active session is cleared so a finished pickup never keeps
 * showing as active.
 */
export function TakeawayStatusBanner({
  sessionId,
  lang,
  onOpen,
}: TakeawayStatusBannerProps) {
  const [tracker, setTracker] = useState<SessionTracker | null>(null);
  const [ready, setReady] = useState(false);
  const [dismissed, setDismissed] = useState(false);
  const announced = useRef(false);
  const cleared = useRef(false);
  const langRef = useRef(lang);

  const t = useCallback(
    (key: Parameters<typeof translate>[1]) => translate(langRef.current, key),
    [],
  );

  useEffect(() => {
    langRef.current = lang;
  }, [lang]);

  useEffect(() => {
    // Browsers need a gesture before they allow sound.
    const unlock = () => unlockAlerts();
    window.addEventListener("pointerdown", unlock, { once: true });
    return () => window.removeEventListener("pointerdown", unlock);
  }, []);

  useEffect(() => {
    announced.current = false;
    cleared.current = false;
    setDismissed(false);
    setReady(false);
    setTracker(null);
    if (!sessionId) return;

    let alive = true;

    const poll = async () => {
      try {
        const data = await fetchSessionTracker(sessionId);
        if (!alive || data.mode !== "takeaway") return;
        setTracker(data);

        const statuses = data.orders.map((order) => order.status);
        const finished =
          statuses.length > 0 &&
          statuses.every(
            (status) => status === "SERVED" || status === "CANCELLED",
          );
        if (finished) {
          // Served is the end of a pickup. Drop the stored session so the
          // bottom bar and this banner do not keep it open.
          if (!cleared.current) {
            cleared.current = true;
            useSessionStore.getState().clear();
          }
          return;
        }

        const isReady = statuses.includes("READY");
        setReady(isReady);
        if (!isReady || announced.current) return;

        announced.current = true;
        // A backgrounded phone suspends its audio context. Resume it first,
        // then ring, so the chime is not silently skipped.
        unlockAlerts();
        window.setTimeout(playReadyChime, 150);
        const number = data.orders[0]?.order_number ?? "";
        const paid = data.bill?.status === "COMPLETED";
        const nepali = langRef.current === "ne";
        showReadyNotification(
          nepali ? "तपाईंको टेकअवे तयार छ" : "Your takeaway is ready",
          nepali
            ? paid
              ? `अर्डर #${number} तयार छ। काउन्टरबाट लिनुहोस्।`
              : `अर्डर #${number} तयार छ। काउन्टरमा भुक्तानी गरी लिनुहोस्।`
            : paid
              ? `Order #${number} is ready. Collect it at the counter.`
              : `Order #${number} is ready. Pay at the counter to collect it.`,
          `tabletap-ready-${sessionId}`,
        );
      } catch (error) {
        // Offline: keep the last known state and retry on the next tick.
        if (!(error instanceof NetworkError) && alive) setTracker(null);
      }
    };

    void poll();
    const timer = window.setInterval(() => void poll(), READY_POLL_MS);
    const refresh = () => {
      if (document.visibilityState === "visible") void poll();
    };
    window.addEventListener("online", refresh);
    document.addEventListener("visibilitychange", refresh);
    return () => {
      alive = false;
      window.clearInterval(timer);
      window.removeEventListener("online", refresh);
      document.removeEventListener("visibilitychange", refresh);
    };
  }, [sessionId]);

  if (!sessionId || !ready || dismissed || !tracker) return null;

  const paid = tracker.bill?.status === "COMPLETED";
  const number = tracker.orders[0]?.order_number;
  const amount = formatNpr(
    tracker.bill?.grand_total_npr ?? tracker.totals.grand_total_npr,
  );

  return (
    <div
      role="alert"
      aria-live="assertive"
      className="fixed inset-x-0 top-0 z-50 px-3 pt-[calc(env(safe-area-inset-top)+0.5rem)]"
    >
      <div className="mx-auto max-w-lg rounded-2xl border border-emerald-300 bg-emerald-50 p-3 shadow-xl ring-1 ring-emerald-900/5 dark:border-emerald-700 dark:bg-emerald-950 dark:text-emerald-50">
        <div className="flex gap-2.5">
          <span
            className="flex h-9 w-9 shrink-0 animate-pulse items-center justify-center rounded-full bg-emerald-600 text-lg text-white"
            aria-hidden="true"
          >
            🔔
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-sm font-bold text-emerald-950 dark:text-emerald-50">
              {t("readyForPickup")}
              {number ? ` · #${number}` : ""}
            </p>
            <p className="mt-0.5 text-xs leading-relaxed text-emerald-900 dark:text-emerald-100">
              {paid
                ? t("readyPaid")
                : `${t("readyPayCounter")} · ${amount}`}
            </p>
            <div className="mt-2 flex gap-2">
              <button
                type="button"
                onClick={onOpen}
                className="rounded-lg bg-emerald-700 px-3 py-1.5 text-xs font-semibold text-white"
              >
                {t("viewOrder")}
              </button>
              <button
                type="button"
                onClick={() => setDismissed(true)}
                className="rounded-lg border border-emerald-300 px-3 py-1.5 text-xs font-semibold text-emerald-800 dark:border-emerald-700 dark:text-emerald-100"
              >
                {t("dismiss")}
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
