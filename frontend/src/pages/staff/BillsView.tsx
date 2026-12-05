import { useCallback, useEffect, useState } from "react";
import {
  fetchBills,
  settleCashBill,
  type ActiveBill,
} from "./staffApi";
import {
  Badge,
  Button,
  Card,
  Empty,
  ErrorNote,
  SectionHeader,
  Spinner,
  type Tone,
} from "./ui";
import { formatNpr } from "../../lib/money";

const STATUS_TONE: Record<string, Tone> = {
  UNPAID: "warn",
  PENDING: "info",
  COMPLETED: "success",
  FAILED: "danger",
};

const METHOD_LABEL: Record<string, string> = {
  ESEWA: "eSewa",
  KHALTI: "Khalti",
  CASH_COUNTER: "Cash",
};

export function BillsView({ token, slug }: { token: string; slug: string }) {
  const [bills, setBills] = useState<ActiveBill[]>([]);
  const [includePaid, setIncludePaid] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busyId, setBusyId] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = useCallback(
    async (silent = false) => {
      if (!silent) setLoading(true);
      try {
        const result = await fetchBills(token, slug, includePaid);
        setBills(result);
        setError(null);
      } catch (loadError) {
        setError(
          loadError instanceof Error ? loadError.message : "Could not load bills.",
        );
      } finally {
        setLoading(false);
      }
    },
    [token, slug, includePaid],
  );

  useEffect(() => {
    void load();
    const interval = window.setInterval(() => void load(true), 15_000);
    return () => window.clearInterval(interval);
  }, [load]);

  async function settle(bill: ActiveBill) {
    if (
      !window.confirm(
        `Take ${formatNpr(bill.grand_total_npr)} in cash for ${
          bill.mode === "takeaway"
            ? "this takeaway"
            : `table ${bill.table_number ?? ""}`
        }?`,
      )
    ) {
      return;
    }
    setBusyId(bill.id);
    setError(null);
    setMessage(null);
    try {
      await settleCashBill(token, bill.id);
      setMessage(
        `Settled ${formatNpr(bill.grand_total_npr)} in cash${
          bill.table_number ? ` · table ${bill.table_number}` : ""
        }.`,
      );
      await load(true);
    } catch (settleError) {
      setError(
        settleError instanceof Error
          ? settleError.message
          : "The bill could not be settled.",
      );
    } finally {
      setBusyId(null);
    }
  }

  const openCount = bills.filter((bill) => bill.status !== "COMPLETED").length;

  return (
    <div>
      <SectionHeader
        title="Bills"
        hint={`${openCount} awaiting settlement · cash, eSewa and Khalti reconcile here`}
        actions={
          <div className="flex items-center gap-2">
            <label className="flex items-center gap-1.5 text-[11px] font-medium text-stone-600">
              <input
                type="checkbox"
                checked={includePaid}
                onChange={(event) => setIncludePaid(event.target.checked)}
                className="h-3.5 w-3.5 accent-brand-600"
              />
              Show settled
            </label>
            <Button size="sm" variant="secondary" onClick={() => void load()}>
              Refresh
            </Button>
          </div>
        }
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

      {loading && bills.length === 0 ? <Spinner label="Loading bills…" /> : null}

      {!loading && bills.length === 0 ? (
        <Empty
          title="No open bills"
          hint="A bill appears when the diner asks for it, or when the counter generates one."
        />
      ) : null}

      <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-3">
        {bills.map((bill) => {
          const paid = bill.status === "COMPLETED";
          return (
            <Card key={bill.id} className="flex flex-col p-4">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-lg font-black leading-tight">
                    {bill.mode === "takeaway"
                      ? "Takeaway"
                      : (bill.table_label ?? `Table ${bill.table_number ?? "?"}`)}
                  </p>
                  <p className="text-[11px] text-stone-500">
                    {bill.mode === "takeaway"
                      ? bill.customer_name ||
                        bill.customer_phone ||
                        "Walk-in pickup"
                      : `Table ${bill.table_number ?? ""}`}
                    {" · "}
                    {new Date(bill.created_at).toLocaleTimeString("en-GB", {
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </p>
                </div>
                <div className="flex flex-col items-end gap-1">
                  <Badge tone={STATUS_TONE[bill.status] ?? "neutral"}>
                    {bill.status}
                  </Badge>
                  {bill.payment_method ? (
                    <span className="text-[10px] text-stone-500">
                      {METHOD_LABEL[bill.payment_method] ?? bill.payment_method}
                    </span>
                  ) : null}
                </div>
              </div>

              <p className="mt-3 text-2xl font-black text-stone-900">
                {formatNpr(bill.grand_total_npr)}
              </p>
              <p className="text-[11px] text-stone-500">
                {formatNpr(bill.subtotal_npr)} + {formatNpr(bill.service_charge_npr)}{" "}
                service + {formatNpr(bill.vat_npr)} VAT
              </p>

              <div className="mt-3">
                {paid ? (
                  <p className="rounded-xl bg-emerald-50 px-3 py-2 text-xs font-semibold text-emerald-800">
                    Paid{" "}
                    {bill.paid_at
                      ? `at ${new Date(bill.paid_at).toLocaleTimeString("en-GB", {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}`
                      : ""}
                    {bill.payment_method
                      ? ` · ${METHOD_LABEL[bill.payment_method] ?? bill.payment_method}`
                      : ""}
                  </p>
                ) : (
                  <Button
                    size="lg"
                    className="w-full"
                    loading={busyId === bill.id}
                    onClick={() => void settle(bill)}
                  >
                    Mark cash paid
                  </Button>
                )}
              </div>
            </Card>
          );
        })}
      </div>
    </div>
  );
}
