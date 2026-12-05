import { Link, useSearchParams } from "react-router-dom";

/**
 * The gateway redirects the WebView here with `?bill_id=`. Confirmation is
 * server-to-server against eSewa/Khalti, so this page only tells the diner what
 * to expect and how to get back to the bill.
 */
export function PaymentReturnPage({ outcome }: { outcome: "success" | "failure" }) {
  const [params] = useSearchParams();
  const billId = params.get("bill_id");

  const success = outcome === "success";

  return (
    <main className="mx-auto flex min-h-dvh max-w-lg flex-col justify-center px-6 py-16">
      <span
        className={`flex h-12 w-12 items-center justify-center rounded-full text-xl ${
          success ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-700"
        }`}
        aria-hidden="true"
      >
        {success ? "✓" : "!"}
      </span>

      <h1 className="mt-4 text-2xl font-bold text-stone-900">
        {success ? "Payment returned" : "Payment cancelled"}
      </h1>
      <p className="mt-3 text-sm leading-relaxed text-stone-600">
        {success
          ? "If the payment went through, your bill updates as soon as the gateway confirms it. Open your order again to check, or show this screen to the counter."
          : "Nothing has been charged. You can try again or pay at the counter."}
      </p>

      {billId ? (
        <p className="mt-4 break-all rounded-lg bg-stone-100 px-3 py-2 text-[10px] text-stone-500">
          Bill {billId}
        </p>
      ) : null}

      <Link
        to="/"
        className="mt-6 inline-flex justify-center rounded-xl bg-brand-600 px-4 py-2.5 text-sm font-semibold text-white"
      >
        Back to the menu
      </Link>
    </main>
  );
}
