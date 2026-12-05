import { useCallback, useEffect, useState } from "react";
import { formatNpr } from "../../lib/money";
import {
  downloadAnalyticsCsv,
  fetchAnalytics,
  saveBlob,
  type Analytics,
} from "../staff/staffApi";
import {
  Button,
  Card,
  ErrorNote,
  SectionHeader,
  Spinner,
  inputClass,
} from "../staff/ui";

function todayLocal(): string {
  const now = new Date();
  const local = new Date(now.getTime() - now.getTimezoneOffset() * 60_000);
  return local.toISOString().slice(0, 10);
}

export function AnalyticsView({ token, slug }: { token: string; slug: string }) {
  const [date, setDate] = useState(todayLocal);
  const [data, setData] = useState<Analytics | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setData(await fetchAnalytics(token, slug, date));
      setError(null);
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "Could not load analytics.",
      );
    } finally {
      setLoading(false);
    }
  }, [token, slug, date]);

  useEffect(() => {
    void load();
  }, [load]);

  async function exportCsv() {
    setDownloading(true);
    setError(null);
    try {
      const blob = await downloadAnalyticsCsv(token, slug, date);
      saveBlob(blob, `${slug}-analytics-${date}.csv`);
    } catch (downloadError) {
      setError(
        downloadError instanceof Error
          ? downloadError.message
          : "The CSV could not be downloaded.",
      );
    } finally {
      setDownloading(false);
    }
  }

  const revenue = Number(data?.revenue_npr ?? 0);
  const dineIn = Number(data?.dine_in_npr ?? 0);
  const dineInShare = revenue > 0 ? Math.round((dineIn / revenue) * 100) : 0;
  const maxQuantity = Math.max(
    1,
    ...(data?.top_dishes.map((dish) => dish.quantity) ?? [1]),
  );

  return (
    <div>
      <SectionHeader
        title="Analytics"
        hint={`Paid bills only · ${data?.timezone ?? "Asia/Kathmandu"}`}
        actions={
          <div className="flex items-end gap-2">
            <input
              type="date"
              value={date}
              onChange={(event) => setDate(event.target.value)}
              className={`${inputClass} w-auto`}
              aria-label="Report date"
            />
            <Button
              size="sm"
              variant="secondary"
              loading={downloading}
              onClick={() => void exportCsv()}
            >
              Export CSV
            </Button>
          </div>
        }
      />

      {error ? (
        <div className="mb-3">
          <ErrorNote message={error} onRetry={() => void load()} />
        </div>
      ) : null}
      {loading && !data ? <Spinner label="Crunching today…" /> : null}

      {data ? (
        <>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
            <Metric
              label="Revenue"
              value={formatNpr(data.revenue_npr)}
              hint={`${data.paid_bills} paid bill${data.paid_bills === 1 ? "" : "s"}`}
            />
            <Metric
              label="Orders"
              value={String(data.orders)}
              hint={`${data.items_sold} items sold`}
            />
            <Metric
              label="Average bill"
              value={formatNpr(data.average_bill_npr)}
              hint="Grand total ÷ paid bills"
            />
            <Metric
              label="Tax & service"
              value={formatNpr(
                (Number(data.vat_npr) + Number(data.service_charge_npr)).toFixed(2),
              )}
              hint={`VAT ${formatNpr(data.vat_npr)} · service ${formatNpr(
                data.service_charge_npr,
              )}`}
            />
          </div>

          <Card className="mt-4 p-4">
            <div className="flex flex-wrap items-baseline justify-between gap-2">
              <h2 className="text-sm font-bold text-stone-900">
                Dine-in vs takeaway
              </h2>
              <p className="text-[11px] text-stone-500">
                {dineInShare}% dine-in · {100 - dineInShare}% takeaway
              </p>
            </div>
            <div
              className="mt-3 flex h-4 overflow-hidden rounded-full bg-stone-100"
              role="img"
              aria-label={`Dine-in ${dineInShare}%, takeaway ${100 - dineInShare}%`}
            >
              <div
                className="bg-brand-600"
                style={{ width: `${dineInShare}%` }}
              />
              <div className="flex-1 bg-sky-400" />
            </div>
            <div className="mt-2 flex flex-wrap gap-4 text-xs">
              <span className="flex items-center gap-1.5 text-stone-700">
                <span className="h-2 w-2 rounded-full bg-brand-600" />
                Dine-in {formatNpr(data.dine_in_npr)}
              </span>
              <span className="flex items-center gap-1.5 text-stone-700">
                <span className="h-2 w-2 rounded-full bg-sky-400" />
                Takeaway {formatNpr(data.takeaway_npr)}
              </span>
            </div>
          </Card>

          <Card className="mt-4 p-4">
            <h2 className="text-sm font-bold text-stone-900">Top-selling dishes</h2>
            {data.top_dishes.length === 0 ? (
              <p className="mt-2 text-xs text-stone-500">
                No paid bills on {data.date}.
              </p>
            ) : (
              <table className="mt-2 w-full text-sm">
                <thead>
                  <tr className="border-b border-stone-100 text-left text-[10px] uppercase tracking-wide text-stone-400">
                    <th className="py-1.5 font-semibold">#</th>
                    <th className="py-1.5 font-semibold">Dish</th>
                    <th className="py-1.5 text-right font-semibold">Qty</th>
                    <th className="py-1.5 text-right font-semibold">Revenue</th>
                    <th className="hidden w-32 py-1.5 sm:table-cell" />
                  </tr>
                </thead>
                <tbody>
                  {data.top_dishes.map((dish, index) => (
                    <tr key={dish.name} className="border-b border-stone-50">
                      <td className="py-2 text-xs text-stone-400">{index + 1}</td>
                      <td className="py-2 text-xs font-medium text-stone-800">
                        {dish.name}
                      </td>
                      <td className="py-2 text-right text-xs">{dish.quantity}</td>
                      <td className="py-2 text-right text-xs">
                        {formatNpr(dish.revenue_npr)}
                      </td>
                      <td className="hidden py-2 pl-3 sm:table-cell">
                        <div className="h-1.5 w-full overflow-hidden rounded-full bg-stone-100">
                          <div
                            className="h-full rounded-full bg-brand-500"
                            style={{
                              width: `${Math.round(
                                (dish.quantity / maxQuantity) * 100,
                              )}%`,
                            }}
                          />
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </Card>
        </>
      ) : null}
    </div>
  );
}

function Metric({
  label,
  value,
  hint,
}: {
  label: string;
  value: string;
  hint: string;
}) {
  return (
    <Card className="p-4">
      <p className="text-[10px] font-semibold uppercase tracking-wide text-stone-400">
        {label}
      </p>
      <p className="mt-1 text-2xl font-black text-stone-900">{value}</p>
      <p className="mt-0.5 text-[10px] text-stone-500">{hint}</p>
    </Card>
  );
}
