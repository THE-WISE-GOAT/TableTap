/**
 * The gateway attempt this tab started, so a return URL that arrives without
 * its own reference (eSewa's failure redirect can be bare) is still verified
 * against the gateway instead of being assumed cancelled.
 *
 * Lives in `sessionStorage`: it belongs to one visit, not to the device.
 */
export type PendingPayment = {
  billId: string;
  gateway: "esewa" | "khalti";
  transactionUuid: string | null;
  pidx: string | null;
  totalAmount: string | null;
  startedAt: number;
};

const KEY_PREFIX = "tabletap:pending-payment:";
/** An attempt older than this cannot be the payment a diner just returned from. */
const MAX_AGE_MS = 2 * 60 * 60 * 1000;

function storageKey(billId: string): string {
  return `${KEY_PREFIX}${billId}`;
}

export function rememberPendingPayment(
  payment: Omit<PendingPayment, "startedAt">,
): void {
  try {
    sessionStorage.setItem(
      storageKey(payment.billId),
      JSON.stringify({ ...payment, startedAt: Date.now() }),
    );
  } catch {
    // Storage can be blocked; verification then relies on the return URL.
  }
}

export function readPendingPayment(billId: string): PendingPayment | null {
  let raw: string | null = null;
  try {
    raw = sessionStorage.getItem(storageKey(billId));
  } catch {
    return null;
  }
  if (!raw) return null;

  try {
    const parsed = JSON.parse(raw) as Partial<PendingPayment>;
    if (parsed.billId !== billId) return null;
    if (
      typeof parsed.startedAt !== "number" ||
      Date.now() - parsed.startedAt > MAX_AGE_MS
    ) {
      forgetPendingPayment(billId);
      return null;
    }
    return {
      billId,
      gateway: parsed.gateway === "khalti" ? "khalti" : "esewa",
      transactionUuid:
        typeof parsed.transactionUuid === "string"
          ? parsed.transactionUuid
          : null,
      pidx: typeof parsed.pidx === "string" ? parsed.pidx : null,
      totalAmount:
        typeof parsed.totalAmount === "string" ? parsed.totalAmount : null,
      startedAt: parsed.startedAt,
    };
  } catch {
    return null;
  }
}

export function forgetPendingPayment(billId: string): void {
  try {
    sessionStorage.removeItem(storageKey(billId));
  } catch {
    // Nothing to clean up if storage is unavailable.
  }
}
