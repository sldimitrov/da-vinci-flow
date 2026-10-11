"use client";

import { useState } from "react";

import { api } from "@/lib/api-client/client";
import { apiError } from "@/lib/api-client/errors";
import type { components } from "@/lib/api-client/schema";
import { formatDate, formatMoney } from "@/lib/formatting";

import { INSTALLMENT_STATE_LABELS, INSTALLMENT_STATE_TONES, PAYMENT_STATUS_LABELS } from "./status";

type Enrollment = components["schemas"]["EnrollmentDetail"];

/**
 * Payments of an ACTIVE (or CLOSED) enrollment: what is paid, what is left and
 * what is late. A person ticks the installments received and confirms them.
 * All figures come from the backend.
 */
export function PaymentsPanel({ enrollment, onSaved, onFailed }: {
  enrollment: Enrollment;
  onSaved: (updated: Enrollment) => void;
  onFailed: (failure: unknown, fallback: string) => void;
}) {
  const installments = enrollment.payment_plan?.installments ?? [];
  const currency = enrollment.currency;
  const canConfirm = enrollment.allowed_actions.includes("confirm_payment");
  const canReverse = enrollment.allowed_actions.includes("reverse_payment");

  const [selected, setSelected] = useState<number[]>([]);
  const [receivedOn, setReceivedOn] = useState(localToday());
  const [reversing, setReversing] = useState<string | null>(null);
  const [reason, setReason] = useState("");

  const confirm = api.useMutation("post", "/api/v1/enrollments/{enrollment_id}/payments");
  const reverse = api.useMutation("post", "/api/v1/payment-allocations/{allocation_id}/reverse");
  const busy = confirm.isPending || reverse.isPending;

  const toggle = (sequenceNo: number) =>
    setSelected(selected.includes(sequenceNo) ? selected.filter((n) => n !== sequenceNo) : [...selected, sequenceNo]);
  // Button label only; the backend records the actual amounts.
  const selectedTotal = installments.filter((i) => selected.includes(i.sequence_no))
    .reduce((sum, i) => sum + Number(i.amount), 0).toFixed(2);

  async function doConfirm() {
    try {
      onSaved(await confirm.mutateAsync({
        params: { path: { enrollment_id: enrollment.id } },
        body: { installments: selected, received_on: receivedOn },
      }));
    } catch (failure) {
      onFailed(failure, "Плащането не можа да бъде потвърдено.");
    }
  }

  async function doReverse(allocationId: string) {
    try {
      onSaved(await reverse.mutateAsync({ params: { path: { allocation_id: allocationId } }, body: { reason } }));
    } catch (failure) {
      onFailed(failure, "Плащането не можа да бъде сторнирано.");
    }
  }

  const reverseError = apiError(reverse.error);

  return (
    <section className="my-6 max-w-3xl space-y-4 rounded-lg border border-border bg-surface p-6">
      <div className="flex items-baseline justify-between">
        <h2 className="text-base font-semibold text-primary">Плащания</h2>
        <span className="text-sm text-muted">{PAYMENT_STATUS_LABELS[enrollment.payment_status]}</span>
      </div>

      <dl className="grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
        <Figure label="Договорена" value={formatMoney(enrollment.agreed_price, currency)} />
        <Figure label="Платено" value={formatMoney(enrollment.paid, currency)} tone="text-success" />
        <Figure label="Остава" value={formatMoney(enrollment.outstanding, currency)} />
        <Figure label="Просрочено" value={formatMoney(enrollment.overdue, currency)}
          tone={Number(enrollment.overdue) > 0 ? "text-danger" : undefined} />
      </dl>

      <table className="w-full text-sm">
        <thead className="text-left text-xs uppercase tracking-wide text-muted">
          <tr>
            {canConfirm && <th className="w-8 py-1"><span className="sr-only">Избор</span></th>}
            <th className="py-1">№</th><th className="py-1">Падеж</th>
            <th className="py-1 text-right">Сума</th><th className="py-1 pl-4">Състояние</th><th />
          </tr>
        </thead>
        <tbody>
          {installments.map((i) => (
            <tr key={i.sequence_no} className="border-t border-border align-top">
              {canConfirm && (
                <td className="py-2">
                  {i.state !== "PAID" && (
                    <input type="checkbox" aria-label={`Избери вноска ${i.sequence_no}`} disabled={busy}
                      checked={selected.includes(i.sequence_no)} onChange={() => toggle(i.sequence_no)} />
                  )}
                </td>
              )}
              <td className="py-2 pr-3">{i.sequence_no}</td>
              <td className="py-2 pr-3">{formatDate(i.due_date)}</td>
              <td className="py-2 pr-3 text-right tabular-nums">{formatMoney(i.amount, currency)}</td>
              <td className="py-2 pl-4">
                <span className={`inline-block rounded border px-2 py-0.5 text-xs font-semibold ${INSTALLMENT_STATE_TONES[i.state]}`}>
                  {INSTALLMENT_STATE_LABELS[i.state]}{i.paid_on && ` ${formatDate(i.paid_on)}`}
                </span>
              </td>
              <td className="py-2 text-right">
                {canReverse && i.allocation_id && reversing !== i.allocation_id && (
                  <button type="button" onClick={() => { setReversing(i.allocation_id); setReason(""); reverse.reset(); }}
                    className="text-xs text-danger hover:underline">Сторнирай</button>
                )}
                {i.allocation_id && reversing === i.allocation_id && (
                  <div className="flex flex-col items-end gap-1">
                    <input autoFocus aria-label="Причина за сторниране" placeholder="Причина" value={reason}
                      onChange={(e) => setReason(e.target.value)}
                      className="w-48 rounded-md border border-border px-2 py-1 text-xs" />
                    {reverseError?.code === "REASON_REQUIRED" && <span className="text-xs text-danger">Въведете причина.</span>}
                    <div className="flex gap-2">
                      <button type="button" onClick={() => setReversing(null)} className="text-xs text-muted hover:underline">Отказ</button>
                      <button type="button" disabled={busy || !reason.trim()} onClick={() => doReverse(i.allocation_id!)}
                        className="text-xs font-medium text-danger hover:underline disabled:opacity-60">
                        {reverse.isPending ? "Сторниране…" : "Потвърди сторно"}
                      </button>
                    </div>
                  </div>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>

      {canConfirm && (
        <div className="flex flex-wrap items-end gap-4 border-t border-border pt-4">
          <label className="text-sm">
            <span className="mb-1 block text-muted">Получено на</span>
            <input type="date" value={receivedOn} max={localToday()} onChange={(e) => setReceivedOn(e.target.value)}
              className="rounded-md border border-border px-2 py-1" />
          </label>
          <button type="button" onClick={doConfirm} disabled={busy || selected.length === 0 || !receivedOn}
            className="ml-auto rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-hover disabled:opacity-60">
            {confirm.isPending ? "Потвърждаване…" : selected.length === 0 ? "Изберете вноски"
              : `Потвърди плащане (${selected.length} ${selected.length === 1 ? "вноска" : "вноски"}, ${formatMoney(selectedTotal, currency)})`}
          </button>
        </div>
      )}
    </section>
  );
}

function Figure({ label, value, tone }: { label: string; value: string; tone?: string }) {
  return (
    <div className="rounded-md border border-border bg-canvas px-3 py-2">
      <dt className="text-xs text-muted">{label}</dt>
      <dd className={`font-semibold tabular-nums ${tone ?? ""}`}>{value}</dd>
    </div>
  );
}

/** Today as "YYYY-MM-DD" in the browser's time zone (the backend rejects future dates). */
function localToday(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
}
