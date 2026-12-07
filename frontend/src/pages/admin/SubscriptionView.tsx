import { useCallback, useEffect, useMemo, useState, type FormEvent } from "react";
import {
  formatKathmandu,
  formatKathmanduDateTime,
  planLabel,
  remainingDays,
} from "../../lib/datetime";
import { formatNpr } from "../../lib/money";
import {
  Badge,
  Button,
  Card,
  ErrorNote,
  Field,
  Modal,
  SectionHeader,
  Spinner,
  inputClass,
  type Tone,
} from "../staff/ui";
import {
  fetchSubscriptionStatus,
  mediaUrl,
  requestRenewal,
  type AdminSubscriptionStatus,
  type PlanOut,
  type SaasPayment,
  type SaasPaymentMethod,
  type SubscriptionState,
} from "../staff/staffApi";

const METHOD_LABELS: Record<SaasPaymentMethod, string> = {
  BANK_TRANSFER: "Bank Transfer",
  ESEWA_QR: "eSewa QR",
  KHALTI_QR: "Khalti QR",
  CASH: "Cash",
};

const STATUS_LABEL: Record<SubscriptionState, string> = {
  ACTIVE: "ACTIVE",
  GRACE_PERIOD: "GRACE PERIOD",
  EXPIRED: "EXPIRED",
  SUSPENDED: "SUSPENDED",
};

function statusTone(status: SubscriptionState): Tone {
  if (status === "ACTIVE") return "success";
  if (status === "GRACE_PERIOD") return "warn";
  return "danger";
}

function paymentTone(status: SaasPayment["status"]): Tone {
  if (status === "APPROVED") return "success";
  if (status === "PENDING") return "warn";
  return "danger";
}

export function SubscriptionView({ token }: { token: string; slug: string }) {
  const [status, setStatus] = useState<AdminSubscriptionStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [renewOpen, setRenewOpen] = useState(false);
  const [selectedPlan, setSelectedPlan] = useState<string>("");
  const [method, setMethod] = useState<SaasPaymentMethod>("BANK_TRANSFER");
  const [reference, setReference] = useState("");
  const [notes, setNotes] = useState("");
  const [proof, setProof] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const next = await fetchSubscriptionStatus(token);
      setStatus(next);
      setError(null);
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "Could not load the subscription.",
      );
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  const plans = useMemo(() => status?.available_plans ?? [], [status]);

  function openRenewal(planCode?: string) {
    const fallback = planCode ?? status?.plan?.code ?? plans[0]?.code ?? "1M";
    setSelectedPlan(fallback);
    setMethod("BANK_TRANSFER");
    setReference("");
    setNotes("");
    setProof(null);
    setMessage(null);
    setError(null);
    setRenewOpen(true);
  }

  async function submitRenewal(event: FormEvent) {
    event.preventDefault();
    if (!selectedPlan) return;
    setSubmitting(true);
    setError(null);
    try {
      await requestRenewal(token, {
        plan_code: selectedPlan,
        payment_method: method,
        reference_code: reference.trim(),
        notes: notes.trim() || null,
        proof,
      });
      setRenewOpen(false);
      setMessage(
        "Renewal request submitted. TableTap will review it and extend your term once approved.",
      );
      await load();
    } catch (submitError) {
      setError(
        submitError instanceof Error
          ? submitError.message
          : "The renewal request could not be submitted.",
      );
    } finally {
      setSubmitting(false);
    }
  }

  if (loading && !status) {
    return <Spinner label="Loading subscription…" />;
  }

  if (!status) {
    return <ErrorNote message={error ?? "Subscription not available."} onRetry={() => void load()} />;
  }

  const plan = status.plan;
  const displayStatus: SubscriptionState = status.manual_cutoff
    ? "SUSPENDED"
    : status.status;

  return (
    <div>
      <SectionHeader
        title="Subscription & Billing"
        hint="Your TableTap plan, renewal requests and payment history."
        actions={
          <>
            <Button size="sm" variant="secondary" onClick={() => void load()}>
              Refresh
            </Button>
            <Button size="sm" onClick={() => openRenewal()}>
              Request Upgrade / Renewal
            </Button>
          </>
        }
      />

      {message ? (
        <p className="mb-3 rounded-xl border border-emerald-200 bg-emerald-50 px-3 py-2 text-xs font-medium text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/40 dark:text-emerald-200">
          {message}
        </p>
      ) : null}
      {error ? (
        <div className="mb-3">
          <ErrorNote message={error} onRetry={() => void load()} />
        </div>
      ) : null}

      {displayStatus !== "ACTIVE" ? (
        <div
          className={`mb-4 rounded-2xl border px-4 py-3 text-sm ${
            displayStatus === "GRACE_PERIOD"
              ? "border-amber-200 bg-amber-50 text-amber-900 dark:border-amber-800 dark:bg-amber-950/40 dark:text-amber-200"
              : "border-red-200 bg-red-50 text-red-800 dark:border-red-900 dark:bg-red-950/40 dark:text-red-200"
          }`}
        >
          <p className="font-semibold">
            {displayStatus === "GRACE_PERIOD"
              ? "You are in the grace period"
              : "The console is in read-only mode"}
          </p>
          <p className="mt-0.5 text-xs leading-relaxed">
            {displayStatus === "GRACE_PERIOD"
              ? `New orders and edits are paused. Grace ends ${formatKathmanduDateTime(
                  status.grace_ends_at,
                )}. Submit a renewal below to restore full service.`
              : "Reads and bill settlement still work, but ordering and edits are blocked until a renewal is approved."}
          </p>
        </div>
      ) : null}

      <Card className="mb-5 p-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wide text-stone-500">
              Current plan
            </p>
            <div className="mt-1 flex flex-wrap items-center gap-2">
              <h2 className="text-2xl font-bold text-stone-900">
                {planLabel(plan?.code)}
              </h2>
              <Badge tone={statusTone(displayStatus)}>
                {STATUS_LABEL[displayStatus]}
              </Badge>
            </div>
            {plan ? (
              <p className="mt-1 text-xs text-stone-500">
                {formatNpr(plan.price_npr)} · {plan.duration_days} days
              </p>
            ) : null}
          </div>
          <div className="text-right">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-stone-500">
              Remaining
            </p>
            <p className="text-lg font-bold text-stone-900">
              {remainingDays(status.ends_at)} days
            </p>
            <p className="text-[10px] text-stone-400">in the paid term</p>
          </div>
        </div>

        <dl className="mt-4 grid gap-3 border-t border-stone-100 pt-4 sm:grid-cols-3">
          <div>
            <dt className="text-[10px] font-semibold uppercase tracking-wide text-stone-500">
              Started
            </dt>
            <dd className="mt-0.5 text-sm text-stone-800">
              {formatKathmandu(status.starts_at)}
            </dd>
          </div>
          <div>
            <dt className="text-[10px] font-semibold uppercase tracking-wide text-stone-500">
              Ends
            </dt>
            <dd className="mt-0.5 text-sm text-stone-800">
              {formatKathmandu(status.ends_at)}
            </dd>
          </div>
          <div>
            <dt className="text-[10px] font-semibold uppercase tracking-wide text-stone-500">
              Grace ends
            </dt>
            <dd className="mt-0.5 text-sm text-stone-800">
              {formatKathmandu(status.grace_ends_at)}
            </dd>
          </div>
        </dl>
        <p className="mt-3 text-[10px] text-stone-400">
          Dates are shown in Asia/Kathmandu time.
        </p>
      </Card>

      <h2 className="mb-2 text-sm font-bold text-stone-900">Plans</h2>
      <div className="mb-6 grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
        {plans.map((entry) => (
          <PlanCard
            key={entry.id}
            plan={entry}
            current={entry.code === plan?.code}
            onChoose={() => openRenewal(entry.code)}
          />
        ))}
      </div>

      <h2 className="mb-2 text-sm font-bold text-stone-900">Payment history</h2>
      {status.payments.length === 0 ? (
        <Card className="px-4 py-8 text-center text-sm text-stone-500">
          No renewal requests yet.
        </Card>
      ) : (
        <Card className="overflow-x-auto">
          <table className="min-w-full text-left text-xs">
            <thead className="border-b border-stone-100 text-[10px] uppercase tracking-wide text-stone-500">
              <tr>
                <th className="px-3 py-2 font-semibold">Submitted</th>
                <th className="px-3 py-2 font-semibold">Plan</th>
                <th className="px-3 py-2 font-semibold">Method</th>
                <th className="px-3 py-2 font-semibold">Reference</th>
                <th className="px-3 py-2 text-right font-semibold">Amount</th>
                <th className="px-3 py-2 font-semibold">Status</th>
                <th className="px-3 py-2 font-semibold">Reviewed</th>
                <th className="px-3 py-2 font-semibold">Proof</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {status.payments.map((payment) => (
                <tr key={payment.id}>
                  <td className="whitespace-nowrap px-3 py-2.5 text-stone-600">
                    {formatKathmanduDateTime(payment.created_at)}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5 font-medium text-stone-800">
                    {planLabel(payment.plan_code)}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5 text-stone-600">
                    {METHOD_LABELS[payment.payment_method as SaasPaymentMethod] ??
                      payment.payment_method}
                  </td>
                  <td className="px-3 py-2.5 font-mono text-[11px] text-stone-600">
                    {payment.reference_code}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5 text-right font-semibold text-stone-800">
                    {formatNpr(payment.amount_npr)}
                  </td>
                  <td className="px-3 py-2.5">
                    <Badge tone={paymentTone(payment.status)}>{payment.status}</Badge>
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5 text-stone-500">
                    {payment.reviewed_at
                      ? formatKathmanduDateTime(payment.reviewed_at)
                      : "—"}
                  </td>
                  <td className="px-3 py-2.5">
                    {payment.proof_image_url ? (
                      <a
                        href={mediaUrl(payment.proof_image_url) ?? "#"}
                        target="_blank"
                        rel="noreferrer"
                        className="text-brand-700 underline dark:text-brand-300"
                      >
                        View
                      </a>
                    ) : (
                      <span className="text-stone-400">—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      <Modal
        open={renewOpen}
        onClose={() => setRenewOpen(false)}
        title="Request upgrade / renewal"
        subtitle="The TableTap team reviews every request before extending your term."
        wide
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setRenewOpen(false)}>
              Cancel
            </Button>
            <Button
              type="submit"
              form="renewal-form"
              loading={submitting}
              disabled={!selectedPlan || reference.trim().length < 3}
            >
              Submit request
            </Button>
          </div>
        }
      >
        <form id="renewal-form" onSubmit={(event) => void submitRenewal(event)} className="space-y-3">
          <Field label="Plan">
            <select
              value={selectedPlan}
              onChange={(event) => setSelectedPlan(event.target.value)}
              className={inputClass}
              required
            >
              {plans.map((entry) => (
                <option key={entry.id} value={entry.code}>
                  {planLabel(entry.code)} — {formatNpr(entry.price_npr)}
                </option>
              ))}
            </select>
          </Field>

          <Field label="Payment method">
            <select
              value={method}
              onChange={(event) =>
                setMethod(event.target.value as SaasPaymentMethod)
              }
              className={inputClass}
            >
              {(Object.keys(METHOD_LABELS) as SaasPaymentMethod[]).map((value) => (
                <option key={value} value={value}>
                  {METHOD_LABELS[value]}
                </option>
              ))}
            </select>
          </Field>

          <Field
            label="Transaction reference"
            hint="Bank voucher number, eSewa/Khalti transaction id, or receipt number."
          >
            <input
              value={reference}
              onChange={(event) => setReference(event.target.value)}
              className={inputClass}
              placeholder="e.g. HS-3M-2082-0002"
              minLength={3}
              maxLength={120}
              required
            />
          </Field>

          <Field label="Note (optional)">
            <textarea
              value={notes}
              onChange={(event) => setNotes(event.target.value.slice(0, 1000))}
              rows={2}
              className={inputClass}
              placeholder="Anything the reviewer should know"
            />
          </Field>

          <Field label="Payment screenshot (optional)" hint="JPEG, PNG or WebP up to 5 MB.">
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp"
              onChange={(event) => setProof(event.target.files?.[0] ?? null)}
              className="block w-full text-xs text-stone-600 file:mr-3 file:rounded-lg file:border-0 file:bg-stone-100 file:px-3 file:py-2 file:text-xs file:font-semibold file:text-stone-700 dark:text-stone-300 dark:file:bg-stone-800 dark:file:text-stone-200"
            />
          </Field>

          <p className="rounded-lg bg-stone-50 px-3 py-2 text-[11px] text-stone-500 dark:bg-stone-800/60 dark:text-stone-400">
            Submitting a request does not extend the term by itself. A TableTap
            superadmin matches your reference against the bank/wallet statement
            and approves it.
          </p>
        </form>
      </Modal>
    </div>
  );
}

function PlanCard({
  plan,
  current,
  onChoose,
}: {
  plan: PlanOut;
  current: boolean;
  onChoose: () => void;
}) {
  return (
    <Card className={`flex flex-col p-4 ${current ? "ring-2 ring-brand-500/40" : ""}`}>
      <div className="flex items-center justify-between gap-2">
        <p className="text-sm font-bold text-stone-900">{planLabel(plan.code)}</p>
        {current ? <Badge tone="brand">Current</Badge> : null}
      </div>
      <p className="mt-2 text-2xl font-bold text-stone-900">
        {formatNpr(plan.price_npr)}
      </p>
      <p className="mt-0.5 text-[11px] text-stone-500">
        {plan.duration_days} days ·{" "}
        {formatNpr((Number(plan.price_npr) / plan.duration_days).toFixed(2))}/day
      </p>
      <Button
        size="sm"
        variant={current ? "secondary" : "primary"}
        className="mt-4"
        onClick={onChoose}
      >
        {current ? "Extend this plan" : "Choose plan"}
      </Button>
    </Card>
  );
}
