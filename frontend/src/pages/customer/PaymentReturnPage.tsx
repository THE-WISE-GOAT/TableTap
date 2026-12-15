import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import {
  ApiError,
  NetworkError,
  lookupKhaltiPayment,
  verifyEsewaPayment,
  type Bill,
} from "../../lib/api";
import {
  forgetPendingPayment,
  readPendingPayment,
} from "../../lib/pendingPayment";
import { useCartStore } from "../../store/cart";
import { useSessionStore } from "../../store/session";

/**
 * The gateway redirects the WebView here. The redirect is only a claim: this
 * page asks the API to verify the attempt with eSewa/Khalti and renders a paid
 * receipt only once the backend has settled the bill. Anything else — pending,
 * cancelled, superseded, offline — is an actionable error with a retry.
 */

type Verification =
  | { kind: "verifying" }
  | { kind: "paid"; bill: Bill }
  | { kind: "error"; title: string; message: string; canRetry: boolean };

const METHOD_LABELS: Record<string, string> = {
  ESEWA: "eSewa",
  KHALTI: "Khalti",
  CASH_COUNTER: "Cash at the counter",
};

type ReturnParams = {
  billId: string | null;
  data: string | null;
  pidx: string | null;
  status: string | null;
  transactionUuid: string | null;
  totalAmount: string | null;
};

function readPaymentReturn(
  params: URLSearchParams,
  pathBillId: string | undefined,
): ReturnParams {
  // eSewa and Khalti both append their own "?data="/"?pidx=" to the return URL
  // even when it already carries "?bill_id=", which turns the first parameter
  // into "bill_id=<uuid>?data=<base64>". Parse that tail as a query string too.
  const rawBill = params.get("bill_id") ?? "";
  const splitAt = rawBill.indexOf("?");
  const queryBillId = splitAt === -1 ? rawBill : rawBill.slice(0, splitAt);
  const tail = new URLSearchParams(splitAt === -1 ? "" : rawBill.slice(splitAt + 1));

  const data = params.get("data") ?? tail.get("data");

  return {
    billId: pathBillId ?? (queryBillId || null),
    // A literal "+" in base64 arrives as a space after URL decoding.
    data: data ? data.replace(/ /g, "+") : null,
    pidx: params.get("pidx") ?? tail.get("pidx"),
    status: params.get("status") ?? tail.get("status"),
    transactionUuid: params.get("transaction_uuid") ?? tail.get("transaction_uuid"),
    totalAmount: params.get("total_amount") ?? tail.get("total_amount"),
  };
}

function failureFor(
  error: unknown,
  options: { gatewayStatus: string | null; khalti: boolean },
): Verification {
  if (error instanceof NetworkError) {
    return {
      kind: "error",
      title: "Still confirming",
      message:
        "You are offline, so the gateway could not be asked yet. Reconnect and check again — nothing is marked paid until the gateway answers.",
      canRetry: true,
    };
  }

  const message =
    error instanceof Error
      ? error.message
      : "We could not confirm the payment.";
  const cancelled =
    options.gatewayStatus === "User canceled" ||
    options.gatewayStatus === "Expired" ||
    /cancel|expire/i.test(message);

  if (cancelled) {
    return {
      kind: "error",
      title:
        options.gatewayStatus === "Expired"
          ? "Payment session expired"
          : "Payment cancelled",
      message: options.khalti
        ? "Khalti reports this payment was not completed. Nothing has been charged to your bill — start again from your order or pay at the counter."
        : "The gateway reports this payment was cancelled or expired. Nothing has been charged — start again from your order or pay at the counter.",
      canRetry: false,
    };
  }

  if (error instanceof ApiError && error.status === 409) {
    return {
      kind: "error",
      title: "This attempt is closed",
      message: `${message} Open your order to see the bill, and start a new payment if it is still unpaid.`,
      canRetry: false,
    };
  }

  return {
    kind: "error",
    title: "Not confirmed yet",
    message: `${message} If money left your account, wait a moment and check again — do not pay twice. The bill only shows paid once the gateway confirms it, and staff can check this bill at the counter.`,
    canRetry: true,
  };
}

export function PaymentReturnPage({ outcome }: { outcome: "success" | "failure" }) {
  const { billId: pathBillId } = useParams<{ billId?: string }>();
  const [params] = useSearchParams();
  const { billId, data, pidx, status, transactionUuid, totalAmount } =
    readPaymentReturn(params, pathBillId);

  // The return URL wins; when it carries no reference (eSewa's failure
  // redirect can be bare) fall back to the attempt this tab started. Either
  // way the gateway is asked before this page says anything about the money.
  const pending = useMemo(
    () => (billId ? readPendingPayment(billId) : null),
    [billId],
  );
  const gatewayPidx = pidx ?? pending?.pidx ?? null;
  const gatewayData = data;
  const gatewayTransaction =
    transactionUuid ?? pending?.transactionUuid ?? null;
  const gatewayTotal = totalAmount ?? pending?.totalAmount ?? null;
  const khaltiReturn = Boolean(gatewayPidx);
  const hasReference = Boolean(
    gatewayPidx || gatewayData || gatewayTransaction,
  );

  const [verification, setVerification] = useState<Verification>({
    kind: "verifying",
  });
  const alive = useRef(true);

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
    };
  }, []);

  const confirm = useCallback(async () => {
    setVerification({ kind: "verifying" });

    if (!billId) {
      setVerification({
        kind: "error",
        title: "Payment return is incomplete",
        message:
          "This link is missing the bill it belongs to. Open your order from the menu to check whether it was paid before trying again.",
        canRetry: false,
      });
      return;
    }

    if (!hasReference) {
      // Nothing can be verified, so the failure URL may only be read as a
      // cancellation. With a reference we always ask the gateway first.
      setVerification(
        outcome === "failure"
          ? {
              kind: "error",
              title: "Payment cancelled",
              message:
                "The gateway returned to this page without a payment reference, so there is nothing to confirm. No payment was settled on your bill — start again from your order or pay at the counter.",
              canRetry: false,
            }
          : {
              kind: "error",
              title: "Nothing to verify yet",
              message:
                "The gateway did not send a payment reference back. Open your bill from the menu and check its status before paying again.",
              canRetry: false,
            },
      );
      return;
    }

    try {
      const bill = gatewayPidx
        ? await lookupKhaltiPayment(billId, gatewayPidx)
        : await verifyEsewaPayment(billId, {
            ...(gatewayData ? { data: gatewayData } : {}),
            ...(gatewayTransaction
              ? { transaction_uuid: gatewayTransaction }
              : {}),
            ...(gatewayTotal ? { total_amount: gatewayTotal } : {}),
          });
      if (!alive.current) return;
      // The visit is settled: neither the gateway attempt nor the customer
      // session should survive into the next diner's visit.
      forgetPendingPayment(billId);
      useSessionStore.getState().clear();
      useCartStore.getState().clear();
      setVerification({ kind: "paid", bill });
    } catch (error) {
      if (!alive.current) return;
      const failure = failureFor(error, {
        gatewayStatus: status,
        khalti: khaltiReturn,
      });
      // A cancelled or closed attempt will never settle; forget it so it
      // cannot be mistaken for the next attempt.
      if (failure.kind === "error" && !failure.canRetry) {
        forgetPendingPayment(billId);
      }
      setVerification(failure);
    }
  }, [
    outcome,
    billId,
    gatewayPidx,
    gatewayData,
    gatewayTransaction,
    gatewayTotal,
    hasReference,
    khaltiReturn,
    status,
  ]);

  useEffect(() => {
    void confirm();
  }, [confirm]);

  if (verification.kind === "paid") {
    const bill = verification.bill;
    return (
      <main className="mx-auto flex min-h-dvh max-w-lg flex-col justify-center px-6 py-16">
        <span
          className="flex h-12 w-12 items-center justify-center rounded-full bg-emerald-100 text-xl text-emerald-700"
          aria-hidden="true"
        >
          ✓
        </span>
        <h1 className="mt-4 text-2xl font-bold text-stone-900">
          Payment complete
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-stone-600">
          The gateway confirmed this payment and your bill is settled. Show this
          screen if the counter asks.
        </p>

        <dl className="mt-6 space-y-3 rounded-xl border border-stone-200 p-4 text-sm">
          <div className="flex items-baseline justify-between gap-4">
            <dt className="text-stone-500">Amount paid</dt>
            <dd className="text-lg font-bold text-stone-900">
              NPR {bill.grand_total_npr}
            </dd>
          </div>
          <div className="flex items-baseline justify-between gap-4">
            <dt className="text-stone-500">Method</dt>
            <dd className="font-medium text-stone-900">
              {bill.payment_method
                ? (METHOD_LABELS[bill.payment_method] ?? bill.payment_method)
                : "Gateway"}
            </dd>
          </div>
          <div className="flex items-baseline justify-between gap-4">
            <dt className="text-stone-500">Status</dt>
            <dd className="font-medium text-emerald-700">Paid</dd>
          </div>
          {bill.paid_at ? (
            <div className="flex items-baseline justify-between gap-4">
              <dt className="text-stone-500">Confirmed</dt>
              <dd className="text-stone-900">
                {new Date(bill.paid_at).toLocaleString()}
              </dd>
            </div>
          ) : null}
        </dl>

        <p className="mt-4 break-all rounded-lg bg-stone-100 px-3 py-2 font-mono text-[11px] text-stone-500">
          Bill {bill.id}
        </p>

        <Link
          to="/"
          className="mt-6 inline-flex justify-center rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white"
        >
          Back to the menu
        </Link>
      </main>
    );
  }

  if (verification.kind === "error") {
    return (
      <main className="mx-auto flex min-h-dvh max-w-lg flex-col justify-center px-6 py-16">
        <span
          className="flex h-12 w-12 items-center justify-center rounded-full bg-amber-100 text-xl text-amber-700"
          aria-hidden="true"
        >
          !
        </span>
        <h1 className="mt-4 text-2xl font-bold text-stone-900">
          {verification.title}
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-stone-600">
          {verification.message}
        </p>

        <div className="mt-6 flex flex-wrap items-center gap-3">
          {verification.canRetry ? (
            <button
              type="button"
              onClick={() => void confirm()}
              className="inline-flex justify-center rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white"
            >
              Check again
            </button>
          ) : null}
          <Link
            to="/"
            className="inline-flex justify-center rounded-xl border border-stone-300 px-4 py-2.5 text-sm font-semibold text-stone-800"
          >
            Back to the menu
          </Link>
        </div>
      </main>
    );
  }

  const gatewayName = gatewayPidx
    ? "Khalti"
    : gatewayData || gatewayTransaction
      ? "eSewa"
      : "the gateway";

  return (
    <main className="mx-auto flex min-h-dvh max-w-lg flex-col justify-center px-6 py-16">
      <span
        className="flex h-12 w-12 items-center justify-center rounded-full bg-stone-100"
        aria-hidden="true"
      >
        <span className="h-5 w-5 animate-spin rounded-full border-2 border-brand-600 border-t-transparent" />
      </span>
      <h1 className="mt-4 text-2xl font-bold text-stone-900">
        Confirming with {gatewayName}…
      </h1>
      <p
        role="status"
        aria-live="polite"
        className="mt-3 text-sm leading-relaxed text-stone-600"
      >
        Do not pay again yet. We are asking {gatewayName} whether this payment
        went through; your bill updates only after it confirms.
      </p>
    </main>
  );
}
