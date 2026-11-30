"use client";

import { useState } from "react";

import { Field, FormError, inputClass } from "@/components/forms/Field";
import { api } from "@/lib/api-client/client";
import { apiError, fieldErrors } from "@/lib/api-client/errors";
import type { components } from "@/lib/api-client/schema";
import { formatDate, formatMoney } from "@/lib/formatting";

import { NetBreakdown } from "./NetBreakdown";
import { CALCULATION_STATUS_LABELS, NET_BLOCKER_LABELS } from "./status";

type Assignment = components["schemas"]["TrainerAssignmentDetail"];

/**
 * The trainer's fee: gross = received revenue × the company's trainer part × this assignment's share
 * (ADR-0002); net = gross minus recognized expenses, contributions and tax by the active legal rules
 * (ADR-0003). Every number comes from the API (preview or stored calculation); nothing is calculated here.
 */
export function FeeSection({ assignment, onSaved }: { assignment: Assignment; onSaved: (a: Assignment) => void }) {
  const { fee_preview: preview, calculation } = assignment;
  const can = (action: Assignment["allowed_actions"][number]) => assignment.allowed_actions.includes(action);
  const currency = assignment.course.currency;

  return (
    <section className="max-w-3xl space-y-4 rounded-lg border border-border bg-surface p-6">
      <h2 className="text-base font-semibold text-primary">Хонорар</h2>
      <p className="text-xs text-muted">
        Изчислява се след приемането на работата: получените плащания по курса × дела на обучителите × дела на това
        възлагане. От брутната сума до нетото — по активните правни правила за всеки месец на услугата.
      </p>

      <ShareRow assignment={assignment} canEdit={can("update_fee_share")} onSaved={onSaved} />

      {calculation ? (
        <CalculationCard calculation={calculation} />
      ) : preview && (
        <div className="space-y-3">
          <h3 className="text-sm font-medium">Ако се изчисли сега</h3>
          <dl className="grid grid-cols-[14rem_1fr] gap-x-6 gap-y-1 text-sm">
            <dt className="text-muted">Получени плащания по курса</dt>
            <dd className="tabular-nums">{formatMoney(preview.revenue_received, preview.currency)}</dd>
            <dt className="text-muted">Дял на обучителите / възлагането</dt>
            <dd className="tabular-nums">{preview.fee_percent}% / {preview.share_percent}%</dd>
          </dl>
          {preview.net_breakdown ? (
            <>
              <NetBreakdown breakdown={preview.net_breakdown} currency={preview.currency} />
              <p className="text-xs text-muted">Предварително, с планирана дата на плащане {formatDate(preview.net_payment_date)}.</p>
            </>
          ) : (
            <>
              <p className="text-sm">
                Предложен хонорар (бруто):{" "}
                <span className="font-semibold tabular-nums">{formatMoney(preview.suggested_gross, preview.currency)}</span>
              </p>
              <Blockers codes={preview.net_blockers} />
            </>
          )}
        </div>
      )}

      {can("calculate") && <CalculateForm assignment={assignment} currency={currency} onSaved={onSaved} />}
      {can("approve_calculation") && calculation?.status === "DRAFT" && (
        <ApproveButton calculationId={calculation.id} onSaved={onSaved} />
      )}
    </section>
  );
}

function Blockers({ codes }: { codes: string[] }) {
  if (codes.length === 0) return null;
  return (
    <div className="rounded-md border border-warning/30 bg-warning/5 px-4 py-3 text-sm text-warning">
      <p className="font-medium">Нетото още не може да се изчисли:</p>
      <ul className="ml-5 list-disc">{codes.map((c) => <li key={c}>{NET_BLOCKER_LABELS[c] ?? c}</li>)}</ul>
    </div>
  );
}

function ShareRow({ assignment, canEdit, onSaved }: { assignment: Assignment; canEdit: boolean;
  onSaved: (a: Assignment) => void }) {
  const [editing, setEditing] = useState(false);
  const [share, setShare] = useState(assignment.fee_share_percent);
  const update = api.useMutation("patch", "/api/v1/trainer-assignments/{assignment_id}");
  const errors = fieldErrors(update.error);
  const total = assignment.fee_preview?.course_shares_total;

  return (
    <div className="text-sm">
      <div className="flex flex-wrap items-center gap-3">
        <span className="text-muted">Дял от хонорара на обучителите по курса:</span>
        <span className="font-semibold tabular-nums">{assignment.fee_share_percent}%</span>
        {total !== undefined && total !== "100.00" && (
          <span className="text-warning">(всички обучители по курса: {total}% — трябва да са 100%)</span>
        )}
        {canEdit && !editing && (
          <button type="button" onClick={() => setEditing(true)} className="text-primary underline">Промени</button>
        )}
      </div>
      {editing && (
        <form className="mt-2 flex flex-wrap items-end gap-3" noValidate onSubmit={(e) => {
          e.preventDefault();
          update.mutate({ params: { path: { assignment_id: assignment.id } },
            body: { fee_share_percent: share.trim().replace(",", ".") } }, { onSuccess: onSaved });
        }}>
          <Field id="fee_share_percent" label="Дял (%)" error={errors.fee_share_percent}>
            <input id="fee_share_percent" inputMode="decimal" value={share} onChange={(e) => setShare(e.target.value)}
              className={inputClass(errors.fee_share_percent)} />
          </Field>
          <button type="submit" disabled={update.isPending || !share.trim()}
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-hover disabled:opacity-60">
            {update.isPending ? "Запазване…" : "Запази"}
          </button>
          <button type="button" onClick={() => setEditing(false)} className="rounded-md border border-border px-4 py-2 text-sm">
            Отказ
          </button>
        </form>
      )}
    </div>
  );
}

function CalculationCard({ calculation }: { calculation: NonNullable<Assignment["calculation"]> }) {
  const tone = calculation.status === "APPROVED" ? "border-success/30" : "border-warning/30";
  return (
    <div className={`space-y-4 rounded-md border p-4 ${tone}`}>
      <h3 className="text-sm font-medium">
        Изчисление (версия {calculation.version_no}) — {CALCULATION_STATUS_LABELS[calculation.status]}
      </h3>
      <dl className="grid grid-cols-[14rem_1fr] gap-x-6 gap-y-1 text-sm">
        <dt className="text-muted">Получени плащания</dt>
        <dd className="tabular-nums">{formatMoney(calculation.revenue_received, calculation.currency)}</dd>
        <dt className="text-muted">Дял на обучителите / възлагането</dt>
        <dd className="tabular-nums">{calculation.fee_percent}% / {calculation.share_percent}%</dd>
        <dt className="text-muted">Предложен хонорар</dt>
        <dd className="tabular-nums">{formatMoney(calculation.suggested_gross, calculation.currency)}</dd>
        {calculation.override_reason && <>
          <dt className="text-muted">Ръчна корекция</dt><dd>{calculation.override_reason}</dd>
        </>}
        {calculation.planned_payment_date && <>
          <dt className="text-muted">Планирано плащане</dt><dd>{formatDate(calculation.planned_payment_date)}</dd>
        </>}
        {calculation.allocation_reason && <>
          <dt className="text-muted">Разпределение по месеци</dt><dd>{calculation.allocation_reason}</dd>
        </>}
        <dt className="text-muted">Декларация</dt><dd>версия {calculation.declaration_version}</dd>
        <dt className="text-muted">Изчислено на</dt><dd>{formatDate(calculation.calculated_at)}</dd>
        {calculation.approved_at && <><dt className="text-muted">Одобрено на</dt><dd>{formatDate(calculation.approved_at)}</dd></>}
      </dl>
      {calculation.breakdown ? (
        <NetBreakdown breakdown={calculation.breakdown} currency={calculation.currency} />
      ) : (
        <p className="text-sm">
          Хонорар (бруто): <span className="font-semibold tabular-nums">
            {formatMoney(calculation.gross_amount, calculation.currency)}</span>{" "}
          <span className="text-muted">— изчислен преди нетото да се добави.</span>
        </p>
      )}
    </div>
  );
}

function CalculateForm({ assignment, currency, onSaved }: { assignment: Assignment; currency: string;
  onSaved: (a: Assignment) => void }) {
  const months = (assignment.fee_preview?.net_breakdown?.months ?? assignment.calculation?.breakdown?.months ?? [])
    .map((m) => m.month);
  const [overriding, setOverriding] = useState(false);
  const [amount, setAmount] = useState("");
  const [reason, setReason] = useState("");
  const [paymentDate, setPaymentDate] = useState(assignment.fee_preview?.net_payment_date ?? "");
  const [splitting, setSplitting] = useState(false);
  const [monthAmounts, setMonthAmounts] = useState<Record<string, string>>({});
  const [splitReason, setSplitReason] = useState("");
  const create = api.useMutation("post", "/api/v1/trainer-assignments/{assignment_id}/calculations");
  const errors = fieldErrors(create.error);
  const failure = create.error && Object.keys(errors).length === 0 ? apiError(create.error) : null;
  const blockers = (failure?.details?.blockers as string[] | undefined) ?? [];
  const hasDraft = assignment.calculation?.status === "DRAFT";

  return (
    <form className="space-y-3 border-t border-border pt-4" noValidate onSubmit={(e) => {
      e.preventDefault();
      create.mutate({ params: { path: { assignment_id: assignment.id } }, body: {
        ...(overriding ? { gross_override: amount.trim().replace(",", "."), override_reason: reason } : {}),
        planned_payment_date: paymentDate || null,
        ...(splitting ? {
          month_amounts: months.map((m) => ({ month: m, amount: (monthAmounts[m] ?? "").trim().replace(",", ".") })),
          allocation_reason: splitReason,
        } : {}),
      } }, { onSuccess: onSaved });
    }}>
      <Field id="planned_payment_date" label="Планирана дата на плащане (определя тримесечието за данъка)"
        error={errors.planned_payment_date}>
        <input id="planned_payment_date" type="date" value={paymentDate} onChange={(e) => setPaymentDate(e.target.value)}
          className={inputClass(errors.planned_payment_date)} />
      </Field>

      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={overriding} onChange={(e) => setOverriding(e.target.checked)} />
        Друга брутна сума вместо предложената (с причина)
      </label>
      {overriding && (
        <div className="grid gap-4 sm:grid-cols-2">
          <Field id="gross_override" label={`Хонорар бруто (${currency})`} error={errors.gross_override}>
            <input id="gross_override" inputMode="decimal" placeholder="0.00" value={amount}
              onChange={(e) => setAmount(e.target.value)} className={inputClass(errors.gross_override)} />
          </Field>
          <Field id="override_reason" label="Причина" error={errors.override_reason}>
            <input id="override_reason" value={reason} maxLength={1000} onChange={(e) => setReason(e.target.value)}
              className={inputClass(errors.override_reason)} />
          </Field>
        </div>
      )}

      {months.length > 1 && (
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={splitting} onChange={(e) => setSplitting(e.target.checked)} />
          Разпредели по месеци вместо целия хонорар в последния месец (с причина)
        </label>
      )}
      {splitting && (
        <div className="space-y-3 rounded-md border border-border bg-canvas p-3">
          <div className="grid gap-3 sm:grid-cols-3">
            {months.map((m) => (
              <Field key={m} id={`month_${m}`} label={`${formatDate(m).slice(3)} (${currency})`}>
                <input id={`month_${m}`} inputMode="decimal" placeholder="0.00" value={monthAmounts[m] ?? ""}
                  onChange={(e) => setMonthAmounts({ ...monthAmounts, [m]: e.target.value })} className={inputClass()} />
              </Field>
            ))}
          </div>
          <Field id="allocation_reason" label="Причина" error={errors.allocation_reason}>
            <input id="allocation_reason" value={splitReason} maxLength={1000} onChange={(e) => setSplitReason(e.target.value)}
              className={inputClass(errors.allocation_reason)} />
          </Field>
          <p className="text-xs text-muted">Сборът трябва да е равен на брутния хонорар.</p>
        </div>
      )}

      {blockers.length > 0 ? <Blockers codes={blockers} />
        : <FormError message={failure ? failure.message ?? "Хонорарът не можа да бъде изчислен." : null} />}
      <button type="submit"
        disabled={create.isPending || (overriding && (!amount.trim() || !reason.trim())) || (splitting && !splitReason.trim())}
        className="rounded-md border border-primary px-4 py-1.5 text-sm font-medium text-primary hover:bg-primary-soft disabled:opacity-60">
        {create.isPending ? "Изчисляване…" : hasDraft ? "Изчисли отново" : "Изчисли хонорара"}
      </button>
    </form>
  );
}

function ApproveButton({ calculationId, onSaved }: { calculationId: string; onSaved: (a: Assignment) => void }) {
  const approve = api.useMutation("post", "/api/v1/calculations/{calculation_id}/approve");
  const failure = approve.error ? apiError(approve.error)?.message ?? "Изчислението не можа да бъде одобрено." : null;
  return (
    <div className="flex flex-wrap items-center gap-4">
      <button type="button" disabled={approve.isPending}
        onClick={() => approve.mutate({ params: { path: { calculation_id: calculationId } } }, { onSuccess: onSaved })}
        className="rounded-md bg-success px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60">
        {approve.isPending ? "Одобряване…" : "Одобри хонорара"}
      </button>
      <span className="text-xs text-muted">След одобрение изчислението се заключва; по-късни плащания и промени в правилата не го променят.</span>
      <FormError message={failure} />
    </div>
  );
}
