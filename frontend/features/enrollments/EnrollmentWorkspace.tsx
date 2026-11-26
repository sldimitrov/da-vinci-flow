"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { Loading } from "@/components/feedback/Loading";
import { Field, FormError, inputClass } from "@/components/forms/Field";
import { PageHeader } from "@/components/shell/PageHeader";
import { api } from "@/lib/api-client/client";
import { apiError, fieldErrors } from "@/lib/api-client/errors";
import type { components } from "@/lib/api-client/schema";
import { formatDate, formatMoney } from "@/lib/formatting";

import { EnrollmentStatusBadge } from "./EnrollmentStatusBadge";
import { PaymentsPanel } from "./PaymentsPanel";
import { BLOCKER_LABELS } from "./status";

type Enrollment = components["schemas"]["EnrollmentDetail"];
type PaymentOption = "ONE_TIME" | "INSTALLMENTS";
type Row = { due_date: string; amount: string };

export function EnrollmentWorkspace({ enrollmentId }: { enrollmentId: string }) {
  const params = { params: { path: { enrollment_id: enrollmentId } } };
  const { data: enrollment, error, isPending } = api.useQuery("get", "/api/v1/enrollments/{enrollment_id}", params);

  if (isPending) return <Loading page />;
  if (error || !enrollment) {
    return <p className="text-danger" role="alert">
      {apiError(error)?.code === "NOT_FOUND" ? "Записването не е намерено." : "Записването не можа да се зареди."}
    </p>;
  }
  // Remount the editors whenever the server data changes, so they start from what was saved.
  return <Workspace key={`${enrollment.status}-${enrollment.agreed_price}-${JSON.stringify(enrollment.payment_plan)}`}
    enrollment={enrollment} queryParams={params} />;
}

function Workspace({ enrollment, queryParams }: { enrollment: Enrollment; queryParams: object }) {
  const queryClient = useQueryClient();
  const draft = enrollment.status === "DRAFT";
  const plan = enrollment.payment_plan;

  const [option, setOption] = useState<PaymentOption>(plan && plan.plan_type !== "ONE_TIME" ? "INSTALLMENTS" : "ONE_TIME");
  const [listPrice, setListPrice] = useState(enrollment.list_price ?? "");
  const [discount, setDiscount] = useState(enrollment.discount_amount === "0.00" ? "" : enrollment.discount_amount);
  const [rows, setRows] = useState<Row[]>(plan?.installments.map((i) => ({ due_date: i.due_date, amount: i.amount })) ?? []);
  const [message, setMessage] = useState<string | null>(null);

  const setPrice = api.useMutation("post", "/api/v1/enrollments/{enrollment_id}/price");
  const setPlan = api.useMutation("post", "/api/v1/enrollments/{enrollment_id}/payment-plan");
  const activate = api.useMutation("post", "/api/v1/enrollments/{enrollment_id}/activate");
  const close = api.useMutation("post", "/api/v1/enrollments/{enrollment_id}/close");
  const path = { enrollment_id: enrollment.id };
  const busy = setPrice.isPending || setPlan.isPending || activate.isPending || close.isPending;

  function saved(updated: Enrollment) {
    queryClient.setQueryData(["get", "/api/v1/enrollments/{enrollment_id}", queryParams], updated);
    queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/enrollments"] });
  }

  function failed(failure: unknown, fallback: string) {
    setMessage(apiError(failure)?.message ?? fallback);
    queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/enrollments/{enrollment_id}", queryParams] });
  }

  async function savePriceAndPlan() {
    setMessage(null);
    try {
      await setPrice.mutateAsync({ params: { path }, body: { list_price: toDecimal(listPrice), discount_amount: toDecimal(discount) || "0.00" } });
      // The backend proposes the installments (one per course month) or the single payment.
      saved(await setPlan.mutateAsync({ params: { path }, body: { option } }));
    } catch (failure) {
      failed(failure, "Цената не можа да бъде запазена.");
    }
  }

  async function saveInstallments() {
    setMessage(null);
    try {
      saved(await setPlan.mutateAsync({
        params: { path },
        body: { option, installments: rows.map((r) => ({ due_date: r.due_date, amount: toDecimal(r.amount) })) },
      }));
    } catch (failure) {
      failed(failure, "Вноските не можаха да бъдат запазени.");
    }
  }

  async function doActivate() {
    setMessage(null);
    try {
      saved(await activate.mutateAsync({ params: { path } }));
    } catch (failure) {
      failed(failure, "Записването не можа да бъде активирано.");
    }
  }

  async function doClose() {
    setMessage(null);
    try {
      saved(await close.mutateAsync({ params: { path } }));
    } catch (failure) {
      failed(failure, "Записването не можа да бъде финализирано.");
    }
  }

  const priceErrors = fieldErrors(setPrice.error);
  const canActivate = enrollment.allowed_actions.includes("activate");
  const canClose = enrollment.allowed_actions.includes("close");

  return (
    <>
      <PageHeader
        title={enrollment.participant.full_name}
        breadcrumbs={["Записвания", enrollment.code]}
        actions={<>
          {canActivate && (
            <button type="button" onClick={doActivate} disabled={busy}
              className="rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover disabled:opacity-60">
              {activate.isPending ? "Активиране…" : "Активирай записването"}
            </button>
          )}
          {canClose && (
            <button type="button" onClick={doClose} disabled={busy}
              className="rounded-md bg-success px-4 py-2 font-medium text-white hover:opacity-90 disabled:opacity-60">
              {close.isPending ? "Финализиране…" : "Финализирай записването"}
            </button>
          )}
        </>}
      />

      <dl className="mb-6 grid max-w-3xl grid-cols-[12rem_1fr] gap-x-6 gap-y-3 rounded-lg border border-border bg-surface p-6 text-sm">
        <dt className="text-muted">Статус</dt><dd><EnrollmentStatusBadge status={enrollment.status} /></dd>
        <dt className="text-muted">Курс</dt>
        <dd><Link href={`/courses/${enrollment.course.id}`} className="text-primary hover:underline">
          {enrollment.course.code} {enrollment.course.name}</Link>
          <span className="ml-2 text-muted">{formatDate(enrollment.course.start_date)} – {formatDate(enrollment.course.end_date)}</span></dd>
        <dt className="text-muted">Курсист</dt>
        <dd><Link href={`/participants/${enrollment.participant.id}`} className="text-primary hover:underline">
          {enrollment.participant.full_name}</Link></dd>
        <dt className="text-muted">Плаща</dt><dd>{enrollment.payer?.display_name ?? "Курсистът"}</dd>
        <dt className="text-muted">Договорена цена</dt>
        <dd className="font-semibold tabular-nums">{formatMoney(enrollment.agreed_price, enrollment.currency)}</dd>
      </dl>

      <FormError message={message} />

      {draft && enrollment.activation_blockers.length > 0 && (
        <div className="my-4 max-w-3xl rounded-md border border-warning/30 bg-warning/5 px-4 py-3 text-sm text-warning">
          <p className="font-medium">За да се активира записването:</p>
          <ul className="ml-5 list-disc">
            {enrollment.activation_blockers.map((b) => <li key={b}>{BLOCKER_LABELS[b] ?? b}</li>)}
          </ul>
        </div>
      )}

      <section className="my-6 max-w-3xl space-y-4 rounded-lg border border-border bg-surface p-6">
        <h2 className="text-base font-semibold text-primary">Цена и начин на плащане</h2>
        <fieldset disabled={!draft || busy} className="space-y-4">
          <div className="flex gap-6 text-sm">
            <label className="flex items-center gap-2">
              <input type="radio" name="option" checked={option === "ONE_TIME"} onChange={() => setOption("ONE_TIME")} />
              Еднократно
            </label>
            <label className="flex items-center gap-2">
              <input type="radio" name="option" checked={option === "INSTALLMENTS"} onChange={() => setOption("INSTALLMENTS")} />
              Месечни вноски
            </label>
          </div>
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="list_price" label={`Цена (${enrollment.currency})`} error={priceErrors.list_price}>
              <input id="list_price" inputMode="decimal" placeholder="0.00" value={listPrice}
                onChange={(e) => setListPrice(e.target.value)} className={inputClass(priceErrors.list_price)} />
            </Field>
            <Field id="discount" label={`Отстъпка (${enrollment.currency}, по избор)`} error={priceErrors.discount_amount}>
              <input id="discount" inputMode="decimal" placeholder="0.00" value={discount}
                onChange={(e) => setDiscount(e.target.value)} className={inputClass(priceErrors.discount_amount)} />
            </Field>
          </div>
          {draft && (
            <button type="button" onClick={savePriceAndPlan} disabled={!listPrice.trim()}
              className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-hover disabled:opacity-60">
              {setPrice.isPending || setPlan.isPending ? "Запазване…" : "Запази цената"}
            </button>
          )}
        </fieldset>
      </section>

      {!draft && plan && <PaymentsPanel enrollment={enrollment} onSaved={saved} onFailed={failed} />}

      {draft && plan && (
        <InstallmentsEditor rows={rows} setRows={setRows} editable={draft && !busy} currency={enrollment.currency}
          agreedPrice={enrollment.agreed_price} oneTime={option === "ONE_TIME"} onSave={saveInstallments}
          saving={setPlan.isPending} />
      )}
    </>
  );
}

function InstallmentsEditor({ rows, setRows, editable, currency, agreedPrice, oneTime, onSave, saving }: {
  rows: Row[]; setRows: (rows: Row[]) => void; editable: boolean; currency: string; agreedPrice: string | null;
  oneTime: boolean; onSave: () => void; saving: boolean;
}) {
  const update = (index: number, field: keyof Row, value: string) =>
    setRows(rows.map((row, i) => (i === index ? { ...row, [field]: value } : row)));
  // Display hint only; the backend checks the total when saving.
  const entered = rows.reduce((sum, r) => sum + (Number(toDecimal(r.amount)) || 0), 0).toFixed(2);

  return (
    <section className="max-w-3xl space-y-3 rounded-lg border border-border bg-surface p-6">
      <h2 className="text-base font-semibold text-primary">{oneTime ? "Плащане" : "Вноски"}</h2>
      <table className="w-full text-sm">
        <thead className="text-left text-xs uppercase tracking-wide text-muted">
          <tr><th className="py-1">№</th><th className="py-1">Падеж</th><th className="py-1 text-right">Сума ({currency})</th><th /></tr>
        </thead>
        <tbody>
          {rows.map((row, index) => (
            <tr key={index} className="border-t border-border">
              <td className="py-1.5 pr-3">{index + 1}</td>
              <td className="py-1.5 pr-3">
                {editable ? <input type="date" aria-label={`Падеж на вноска ${index + 1}`} value={row.due_date}
                  onChange={(e) => update(index, "due_date", e.target.value)} className="rounded-md border border-border px-2 py-1" />
                  : formatDate(row.due_date)}
              </td>
              <td className="py-1.5 pr-3 text-right tabular-nums">
                {editable && !oneTime ? <input inputMode="decimal" aria-label={`Сума на вноска ${index + 1}`} value={row.amount}
                  onChange={(e) => update(index, "amount", e.target.value)} className="w-28 rounded-md border border-border px-2 py-1 text-right" />
                  : formatMoney(row.amount, currency)}
              </td>
              <td className="py-1.5 text-right">
                {editable && !oneTime && rows.length > 1 && (
                  <button type="button" onClick={() => setRows(rows.filter((_, i) => i !== index))}
                    className="text-xs text-danger hover:underline">Премахни</button>
                )}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {editable && (
        <div className="flex flex-wrap items-center gap-4">
          {!oneTime && (
            <button type="button" onClick={() => setRows([...rows, { due_date: rows.at(-1)?.due_date ?? "", amount: "" }])}
              className="text-sm text-primary hover:underline">+ Добави вноска</button>
          )}
          <span className={`text-sm ${agreedPrice && entered !== Number(agreedPrice).toFixed(2) ? "text-warning" : "text-muted"}`}>
            Сбор: {formatMoney(entered, currency)} от {formatMoney(agreedPrice, currency)}
          </span>
          <button type="button" onClick={onSave} disabled={saving}
            className="ml-auto rounded-md border border-primary px-4 py-1.5 text-sm font-medium text-primary hover:bg-primary-soft disabled:opacity-60">
            {saving ? "Запазване…" : oneTime ? "Запази датата" : "Запази вноските"}
          </button>
        </div>
      )}
    </section>
  );
}

/** "316,50" → "316.50": users may type a decimal comma; the API wants a dot. */
function toDecimal(value: string): string {
  return value.trim().replace(/\s/g, "").replace(",", ".");
}
