"use client";

import { useState } from "react";

import { Field, FormError, inputClass } from "@/components/forms/Field";
import { api } from "@/lib/api-client/client";
import { apiError, fieldErrors } from "@/lib/api-client/errors";
import type { components } from "@/lib/api-client/schema";
import { formatDate, formatMoney } from "@/lib/formatting";

import { localToday } from "./dates";

type Assignment = components["schemas"]["TrainerAssignmentDetail"];

const SHOWN_FROM: Assignment["status"][] = ["CONTRACTED", "PAID", "REPORTED"];

/**
 * Paid and reported, marked by hand (ADR-0004): the transfer is made outside the system. The amount shown is
 * the approved calculation's net; the backend decides which buttons are allowed.
 */
export function PaymentSection({ assignment, onSaved }: { assignment: Assignment; onSaved: (a: Assignment) => void }) {
  const path = { assignment_id: assignment.id };
  const can = (action: Assignment["allowed_actions"][number]) => assignment.allowed_actions.includes(action);
  const [paidOn, setPaidOn] = useState(localToday());
  const [undoing, setUndoing] = useState(false);
  const [reason, setReason] = useState("");
  const markPaid = api.useMutation("post", "/api/v1/trainer-assignments/{assignment_id}/mark-paid");
  const undo = api.useMutation("post", "/api/v1/trainer-assignments/{assignment_id}/undo-payment");
  const markReported = api.useMutation("post", "/api/v1/trainer-assignments/{assignment_id}/mark-reported");
  const busy = markPaid.isPending || undo.isPending || markReported.isPending;

  if (!SHOWN_FROM.includes(assignment.status)) return null;

  const approved = assignment.calculation?.status === "APPROVED" ? assignment.calculation : null;
  const paidErrors = fieldErrors(markPaid.error);
  const failure = [markPaid, undo, markReported].map((m) => m.error).find(Boolean);
  const failureMessage = failure && Object.keys(paidErrors).length === 0 && Object.keys(fieldErrors(undo.error)).length === 0
    ? apiError(failure)?.message ?? "Промяната не можа да бъде записана." : null;

  return (
    <section className="max-w-3xl space-y-4 rounded-lg border border-border bg-surface p-6">
      <h2 className="text-base font-semibold text-primary">Плащане и отчитане</h2>

      <dl className="grid grid-cols-[12rem_1fr] gap-x-6 gap-y-2 text-sm">
        {approved?.net_amount && <>
          <dt className="text-muted">Нето за плащане</dt>
          <dd className="font-semibold tabular-nums">{formatMoney(approved.net_amount, approved.currency)}</dd>
        </>}
        <dt className="text-muted">Платено на</dt>
        <dd>{assignment.paid_on ? formatDate(assignment.paid_on) : <span className="text-muted">още не</span>}</dd>
        <dt className="text-muted">Отчетено към НАП</dt>
        <dd>{assignment.reported_at ? formatDate(assignment.reported_at) : <span className="text-muted">още не</span>}</dd>
      </dl>

      {can("mark_paid") && (
        <div className="flex flex-wrap items-end gap-4 border-t border-border pt-4">
          <Field id="paid_on" label="Дата на плащане" error={paidErrors.paid_on}>
            <input id="paid_on" type="date" value={paidOn} max={localToday()} onChange={(e) => setPaidOn(e.target.value)}
              className={inputClass(paidErrors.paid_on)} />
          </Field>
          <button type="button" disabled={busy || !paidOn}
            onClick={() => markPaid.mutate({ params: { path }, body: { paid_on: paidOn } }, { onSuccess: onSaved })}
            className="rounded-md bg-success px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60">
            {markPaid.isPending ? "Записване…" : "Отбележи като платено"}
          </button>
          <p className="basis-full text-xs text-muted">
            Преводът се прави извън системата. Датата на плащане определя месеца в D1 / D6.
          </p>
        </div>
      )}

      {(can("mark_reported") || can("undo_payment")) && !undoing && (
        <div className="flex flex-wrap gap-3 border-t border-border pt-4">
          {can("mark_reported") && (
            <button type="button" disabled={busy}
              onClick={() => markReported.mutate({ params: { path } }, { onSuccess: onSaved })}
              className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-hover disabled:opacity-60">
              {markReported.isPending ? "Записване…" : "Отбележи като отчетено"}
            </button>
          )}
          {can("undo_payment") && (
            <button type="button" disabled={busy} onClick={() => setUndoing(true)}
              className="rounded-md border border-danger/40 px-4 py-2 text-sm font-medium text-danger hover:bg-danger/5">
              Отмени плащането
            </button>
          )}
        </div>
      )}

      {undoing && (
        <div className="space-y-3 border-t border-border pt-4">
          <Field id="undo_reason" label="Причина за отмяна" error={fieldErrors(undo.error).reason}>
            <input id="undo_reason" autoFocus value={reason} maxLength={1000} onChange={(e) => setReason(e.target.value)}
              className={inputClass(fieldErrors(undo.error).reason)} />
          </Field>
          <p className="text-xs text-muted">Възлагането се връща в „Договорено“. Отбелязването остава в одита.</p>
          <div className="flex gap-3">
            <button type="button" disabled={busy || !reason.trim()}
              onClick={() => undo.mutate({ params: { path }, body: { reason } }, { onSuccess: onSaved })}
              className="rounded-md bg-danger px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60">
              {undo.isPending ? "Отмяна…" : "Потвърди отмяната"}
            </button>
            <button type="button" onClick={() => setUndoing(false)} className="rounded-md border border-border px-4 py-2 text-sm">
              Отказ
            </button>
          </div>
        </div>
      )}

      <FormError message={failureMessage} />
    </section>
  );
}
