import { useEffect, useState } from "react";
import { formatKathmanduDateTime, remainingText } from "../../lib/datetime";
import {
  fetchSubscriptionStatus,
  type AdminSubscriptionStatus,
} from "../staff/staffApi";

/**
 * Shows only when the tenant can no longer write. Reads (bills, analytics,
 * VAT exports) keep working, so the copy says "read-only", not "unavailable".
 */
export function SubscriptionBanner({
  token,
  onOpenSubscription,
}: {
  token: string;
  onOpenSubscription?: () => void;
}) {
  const [status, setStatus] = useState<AdminSubscriptionStatus | null>(null);

  useEffect(() => {
    let alive = true;
    const load = async () => {
      try {
        const next = await fetchSubscriptionStatus(token);
        if (alive) setStatus(next);
      } catch {
        // A banner is not worth breaking the kitchen screen over.
      }
    };
    void load();
    const timer = window.setInterval(() => void load(), 60_000);
    return () => {
      alive = false;
      window.clearInterval(timer);
    };
  }, [token]);

  if (!status || status.status === "ACTIVE") return null;

  const suspended = status.manual_cutoff;
  const inGrace = status.status === "GRACE_PERIOD";

  return (
    <div
      role="status"
      className={`mb-4 flex flex-wrap items-start justify-between gap-3 rounded-2xl border px-4 py-3 text-sm ${
        inGrace
          ? "border-amber-200 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
          : "border-red-200 bg-red-50 text-red-800 dark:border-red-900 dark:bg-red-950/40 dark:text-red-200"
      }`}
    >
      <div className="min-w-0">
        <p className="font-semibold">
          {inGrace
            ? "Subscription grace period"
            : suspended
              ? "Access suspended by TableTap"
              : "Subscription expired — read-only mode"}
        </p>
        <p className="mt-0.5 text-xs leading-relaxed">
          {inGrace ? (
            <>
              New orders, menu edits and staff changes are paused. Grace ends{" "}
              <strong>{formatKathmanduDateTime(status.grace_ends_at)}</strong> (
              {remainingText(status.grace_ends_at)} left). Existing bills can
              still be settled.
            </>
          ) : (
            <>
              {suspended
                ? "This restaurant's access was cut off by the platform team."
                : "The paid term and grace period have both ended."}{" "}
              You can still read reports and settle open bills, but ordering,
              menu edits, QR generation and team changes are blocked until the
              subscription is renewed.
            </>
          )}
        </p>
      </div>
      {onOpenSubscription ? (
        <button
          type="button"
          onClick={onOpenSubscription}
          className={`shrink-0 rounded-lg px-3 py-1.5 text-xs font-semibold text-white ${
            inGrace ? "bg-amber-700 hover:bg-amber-800" : "bg-red-700 hover:bg-red-800"
          }`}
        >
          {inGrace ? "Renew now" : "View subscription"}
        </button>
      ) : null}
    </div>
  );
}
