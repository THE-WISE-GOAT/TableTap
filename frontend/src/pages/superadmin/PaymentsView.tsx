import { useCallback, useEffect, useState } from "react";
import { mediaUrl } from "../../lib/api";
import { formatKathmanduDateTime } from "../../lib/datetime";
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
  fetchPayments,
  reviewPayment,
  type SaasPayment,
} from "./superadminApi";
import { paymentMethodLabel } from "./shared";

type Decision = "APPROVED" | "REJECTED";

function paymentTone(status: SaasPayment["status"]): Tone {
  if (status === "APPROVED") return "success";
  if (status === "PENDING") return "warn";
  return "danger";
}

export function PaymentsView({ token }: { token: string }) {
  const [payments, setPayments] = useState<SaasPayment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const [review, setReview] = useState<{
    payment: SaasPayment;
    decision: Decision;
  } | null>(null);
  const [notes, setNotes] = useState("");
  const [busy, setBusy] = useState(false);
  const [reviewError, setReviewError] = useState<string | null>(null);
  const [proof, setProof] = useState<SaasPayment | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      setPayments(await fetchPayments(token));
      setError(null);
    } catch (loadError) {
      setError(
        loadError instanceof Error
          ? loadError.message
          : "Could not load the payment queue.",
      );
    } finally {
      setLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void load();
  }, [load]);

  function openReview(payment: SaasPayment, decision: Decision) {
    setReview({ payment, decision });
    setNotes("");
    setReviewError(null);
  }

  async function submitReview() {
    if (!review) return;
    setBusy(true);
    setReviewError(null);
    try {
      const updated = await reviewPayment(token, review.payment.id, {
        status: review.decision,
        notes: notes.trim() || null,
      });
      setPayments((current) =>
        current.map((entry) => (entry.id === updated.id ? updated : entry)),
      );
      setMessage(
        review.decision === "APPROVED"
          ? `${review.payment.restaurant_name ?? "Tenant"} renewed — its term was extended.`
          : `Payment claim rejected for ${review.payment.restaurant_name ?? "the tenant"}.`,
      );
      setReview(null);
    } catch (reviewFailure) {
      setReviewError(
        reviewFailure instanceof Error
          ? reviewFailure.message
          : "The decision could not be saved.",
      );
    } finally {
      setBusy(false);
    }
  }

  const pending = payments.filter((payment) => payment.status === "PENDING");
  const history = payments.filter((payment) => payment.status !== "PENDING");

  return (
    <div>
      <SectionHeader
        title="Renewal payments"
        hint="Match each reference against the bank or wallet statement before approving."
        actions={
          <Button size="sm" variant="secondary" onClick={() => void load()}>
            Refresh
          </Button>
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

      {loading && payments.length === 0 ? (
        <Spinner label="Loading payments…" />
      ) : null}

      <h2 className="mb-2 text-sm font-bold text-stone-900">
        Waiting for review{" "}
        <span className="ml-1 text-xs font-semibold text-amber-700">
          {pending.length}
        </span>
      </h2>
      {pending.length === 0 ? (
        <Card className="mb-5 px-4 py-6 text-center text-xs text-stone-500">
          No pending claims. Every renewal is reviewed.
        </Card>
      ) : (
        <div className="mb-5 space-y-3">
          {pending.map((payment) => (
            <Card key={payment.id} className="p-4">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-sm font-bold text-stone-900">
                    {payment.restaurant_name ?? "Restaurant"}
                  </p>
                  <p className="mt-0.5 text-[12px] text-stone-500">
                    {payment.restaurant_slug} · {payment.plan_code ?? "plan"} ·{" "}
                    {formatKathmanduDateTime(payment.created_at)}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <span className="text-sm font-bold text-stone-900">
                    {formatNpr(payment.amount_npr)}
                  </span>
                  <Badge tone="warn">PENDING</Badge>
                </div>
              </div>

              <dl className="mt-3 grid gap-2 border-t border-stone-100 pt-3 text-[12px] sm:grid-cols-3">
                <div>
                  <dt className="font-semibold uppercase tracking-wide text-stone-400">
                    Method
                  </dt>
                  <dd className="mt-0.5 text-stone-700">
                    {paymentMethodLabel(payment.payment_method)}
                  </dd>
                </div>
                <div className="sm:col-span-2">
                  <dt className="font-semibold uppercase tracking-wide text-stone-400">
                    Reference
                  </dt>
                  <dd className="mt-0.5 break-all font-mono text-stone-700">
                    {payment.reference_code}
                  </dd>
                </div>
                {payment.notes ? (
                  <div className="sm:col-span-3">
                    <dt className="font-semibold uppercase tracking-wide text-stone-400">
                      Owner note
                    </dt>
                    <dd className="mt-0.5 text-stone-700">{payment.notes}</dd>
                  </div>
                ) : null}
              </dl>

              <div className="mt-3 flex flex-wrap items-center gap-2">
                {payment.proof_image_url ? (
                  <Button
                    size="sm"
                    variant="secondary"
                    onClick={() => setProof(payment)}
                  >
                    View proof
                  </Button>
                ) : (
                  <span className="text-[12px] text-stone-400">
                    No screenshot attached
                  </span>
                )}
                <Button
                  size="sm"
                  variant="success"
                  onClick={() => openReview(payment, "APPROVED")}
                >
                  Approve
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  onClick={() => openReview(payment, "REJECTED")}
                >
                  Reject
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}

      <h2 className="mb-2 text-sm font-bold text-stone-900">History</h2>
      {history.length === 0 ? (
        <Card className="px-4 py-6 text-center text-xs text-stone-500">
          No reviewed payments yet.
        </Card>
      ) : (
        <Card className="overflow-x-auto">
          <table className="min-w-full text-left text-xs">
            <thead className="border-b border-stone-100 text-[11px] uppercase tracking-wide text-stone-500">
              <tr>
                <th className="px-3 py-2 font-semibold">Restaurant</th>
                <th className="px-3 py-2 font-semibold">Plan</th>
                <th className="px-3 py-2 font-semibold">Method</th>
                <th className="px-3 py-2 font-semibold">Reference</th>
                <th className="px-3 py-2 text-right font-semibold">Amount</th>
                <th className="px-3 py-2 font-semibold">Status</th>
                <th className="px-3 py-2 font-semibold">Reviewed</th>
                <th className="px-3 py-2 font-semibold">Note</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100">
              {history.map((payment) => (
                <tr key={payment.id}>
                  <td className="px-3 py-2.5">
                    <p className="font-medium text-stone-900">
                      {payment.restaurant_name ?? "Restaurant"}
                    </p>
                    <p className="text-[11px] text-stone-500">
                      {payment.restaurant_slug}
                    </p>
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5 text-stone-600">
                    {payment.plan_code ?? "—"}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5 text-stone-600">
                    {paymentMethodLabel(payment.payment_method)}
                  </td>
                  <td className="px-3 py-2.5 font-mono text-[11px] text-stone-600">
                    {payment.reference_code}
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5 text-right font-semibold text-stone-800">
                    {formatNpr(payment.amount_npr)}
                  </td>
                  <td className="px-3 py-2.5">
                    <Badge tone={paymentTone(payment.status)}>
                      {payment.status}
                    </Badge>
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5 text-stone-500">
                    {payment.reviewed_at
                      ? formatKathmanduDateTime(payment.reviewed_at)
                      : "—"}
                  </td>
                  <td className="max-w-[220px] px-3 py-2.5 text-stone-500">
                    {payment.notes ?? "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </Card>
      )}

      <Modal
        open={review !== null}
        onClose={() => setReview(null)}
        title={
          review?.decision === "APPROVED"
            ? "Approve this payment?"
            : "Reject this payment?"
        }
        subtitle={
          review
            ? `${review.payment.restaurant_name ?? "Tenant"} · ${formatNpr(
                review.payment.amount_npr,
              )} · ${review.payment.reference_code}`
            : undefined
        }
        footer={
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setReview(null)}>
              Cancel
            </Button>
            <Button
              variant={review?.decision === "APPROVED" ? "primary" : "danger"}
              loading={busy}
              onClick={() => void submitReview()}
            >
              {review?.decision === "APPROVED" ? "Approve & extend" : "Reject"}
            </Button>
          </div>
        }
      >
        {reviewError ? (
          <div className="mb-3">
            <ErrorNote message={reviewError} />
          </div>
        ) : null}
        <p className="rounded-lg bg-stone-50 px-3 py-2 text-[12px] leading-relaxed text-stone-600 dark:bg-stone-800/60 dark:text-stone-300">
          {review?.decision === "APPROVED"
            ? "Approval extends the tenant's paid term from the later of today and the current end date. It does not clear a manual cutoff."
            : "Rejecting keeps the current term unchanged. The owner sees the note on their subscription screen."}
        </p>
        <div className="mt-3">
          <Field
            label="Note (optional)"
            hint="Shown to the restaurant owner and kept in the ledger."
          >
            <textarea
              value={notes}
              onChange={(event) => setNotes(event.target.value.slice(0, 1000))}
              rows={3}
              className={inputClass}
              placeholder={
                review?.decision === "APPROVED"
                  ? "Matched against the Nabil Bank statement"
                  : "Reference not found in the wallet statement"
              }
            />
          </Field>
        </div>
      </Modal>

      <Modal
        open={proof !== null}
        onClose={() => setProof(null)}
        title="Payment proof"
        subtitle={
          proof
            ? `${proof.restaurant_name ?? "Tenant"} · ${proof.reference_code}`
            : undefined
        }
      >
        {proof?.proof_image_url ? (
          <img
            src={mediaUrl(proof.proof_image_url) ?? ""}
            alt={`Payment proof from ${proof.restaurant_name ?? "restaurant"}`}
            className="mx-auto max-h-[70vh] w-auto rounded-xl border border-stone-200"
          />
        ) : null}
      </Modal>
    </div>
  );
}
