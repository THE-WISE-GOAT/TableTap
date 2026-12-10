import { useCallback, useEffect, useState } from "react";
import { formatKathmandu } from "../../lib/datetime";
import { formatNpr } from "../../lib/money";
import { Badge, Card, ErrorNote, Spinner } from "../staff/ui";
import {
  fetchPayments,
  fetchRestaurants,
  type SaasPayment,
  type SuperadminRestaurant,
} from "./superadminApi";
import {
  paymentMethodLabel,
  statusLabel,
  statusTone,
  tenantStatus,
} from "./shared";

export function OverviewView({ token }: { token: string }) {
  const [restaurants, setRestaurants] = useState<SuperadminRestaurant[]>([]);
  const [payments, setPayments] = useState<SaasPayment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [tenants, ledger] = await Promise.all([
        fetchRestaurants(token),
        fetchPayments(token),
      ]);
      setRestaurants(tenants);
      setPayments(ledger);
      setError(null);
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "Could not load the platform overview.",
      );
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  if (loading && restaurants.length === 0) return <Spinner label="Loading platform…" />;
  if (error) return <ErrorNote message={error} onRetry={() => void load()} />;

  const statuses = restaurants.map(tenantStatus);
  const active = statuses.filter((status) => status === "ACTIVE").length;
  const grace = statuses.filter((status) => status === "GRACE_PERIOD").length;
  const suspended = statuses.filter(
    (status) => status === "EXPIRED" || status === "SUSPENDED",
  ).length;
  const pending = payments.filter((payment) => payment.status === "PENDING");
  const revenue = payments
    .filter((payment) => payment.status === "APPROVED")
    .reduce((sum, payment) => sum + Number(payment.amount_npr), 0);

  const attention = restaurants
    .filter((restaurant) => tenantStatus(restaurant) !== "ACTIVE")
    .sort((a, b) => (a.name < b.name ? -1 : 1));

  return (
    <div>
      <div className="mb-5 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        <Kpi label="Restaurants & hotels" value={restaurants.length} hint="All tenants" />
        <Kpi
          label="Active"
          value={active}
          hint={`${grace} in grace · ${suspended} cut off`}
          tone="text-emerald-700 dark:text-emerald-300"
        />
        <Kpi
          label="Pending renewals"
          value={pending.length}
          hint="Waiting for review"
          tone="text-amber-700 dark:text-amber-300"
        />
        <Kpi
          label="Approved SaaS revenue"
          value={formatNpr(revenue.toFixed(2))}
          hint="All-time, NPR"
        />
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card className="p-4">
          <h2 className="text-sm font-bold text-stone-900">Tenants needing attention</h2>
          <p className="mt-0.5 text-[11px] text-stone-500">
            Grace-period and cut-off tenants. Worst first — each one needs a
            manual review.
          </p>
          {attention.length === 0 ? (
            <p className="mt-4 rounded-xl bg-emerald-50 px-3 py-3 text-xs text-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">
              Every tenant is fully paid. Nothing to chase today.
            </p>
          ) : (
            <ul className="mt-3 divide-y divide-stone-100">
              {attention.map((restaurant) => {
                const status = tenantStatus(restaurant);
                return (
                  <li key={restaurant.id} className="flex items-center justify-between gap-3 py-2.5">
                    <div className="min-w-0">
                      <p className="truncate text-sm font-medium text-stone-900">
                        {restaurant.name}
                      </p>
                      <p className="truncate text-[11px] text-stone-500">
                        {restaurant.slug} · ended{" "}
                        {formatKathmandu(restaurant.subscription?.ends_at)}
                      </p>
                    </div>
                    <Badge tone={statusTone(status)}>{statusLabel(status)}</Badge>
                  </li>
                );
              })}
            </ul>
          )}
        </Card>

        <Card className="p-4">
          <h2 className="text-sm font-bold text-stone-900">Latest renewal requests</h2>
          <p className="mt-0.5 text-[11px] text-stone-500">
            Newest claims from restaurant owners.
          </p>
          {payments.length === 0 ? (
            <p className="mt-4 text-xs text-stone-500">No payment claims yet.</p>
          ) : (
            <ul className="mt-3 divide-y divide-stone-100">
              {payments.slice(0, 5).map((payment) => (
                <li key={payment.id} className="flex items-center justify-between gap-3 py-2.5">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-stone-900">
                      {payment.restaurant_name ?? "Restaurant"}
                    </p>
                    <p className="truncate text-[11px] text-stone-500">
                      {paymentMethodLabel(payment.payment_method)} ·{" "}
                      {payment.reference_code}
                    </p>
                  </div>
                  <div className="flex shrink-0 items-center gap-2">
                    <span className="text-xs font-semibold text-stone-700">
                      {formatNpr(payment.amount_npr)}
                    </span>
                    <Badge
                      tone={
                        payment.status === "APPROVED"
                          ? "success"
                          : payment.status === "PENDING"
                            ? "warn"
                            : "danger"
                      }
                    >
                      {payment.status}
                    </Badge>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>
    </div>
  );
}

function Kpi({
  label,
  value,
  hint,
  tone = "text-stone-900",
}: {
  label: string;
  value: string | number;
  hint: string;
  tone?: string;
}) {
  return (
    <Card className="p-4">
      <p className="text-[10px] font-semibold uppercase tracking-wide text-stone-500">
        {label}
      </p>
      <p className={`mt-1 text-3xl font-bold ${tone}`}>{value}</p>
      <p className="mt-0.5 text-[11px] text-stone-400">{hint}</p>
    </Card>
  );
}
