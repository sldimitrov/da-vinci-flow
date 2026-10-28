"use client";

import { FileDown } from "lucide-react";
import { useState } from "react";

import { FormError } from "@/components/forms/Field";
import { api } from "@/lib/api-client/client";
import { apiError } from "@/lib/api-client/errors";
import type { components } from "@/lib/api-client/schema";
import { formatDate, formatMoney } from "@/lib/formatting";

type Assignment = components["schemas"]["TrainerAssignmentDetail"];
type Declaration = components["schemas"]["InsuranceDeclaration"];
type Month = components["schemas"]["InsuranceDeclarationMonth"];
type Answer = boolean | null;

const STATUS_LABELS: Record<Declaration["status"], string> = {
  DRAFT: "Чернова", CONFIRMED: "Потвърдена", SUPERSEDED: "Заменена",
};

/** What still blocks confirming (codes from the API), in plain language. */
const BLOCKER_LABELS: Record<string, string> = {
  DECLARED_AT_MISSING: "Липсва дата на декларацията.",
  SELF_INSURED_MISSING: "Не е отговорено дали е самоосигуряващо се лице.",
  PENSIONER_MISSING: "Не е отговорено дали има отпусната пенсия.",
  MONTH_INSURED_MISSING: "Не е отговорено дали е осигурен/а на друго основание",
  MONTH_INCOME_MISSING: "Липсва осигурителният доход от друго основание (или „неизвестен“)",
};

/**
 * The trainer's insurance and tax status declaration (form 02). An admin types in the
 * trainer's answers; "—" means not answered, never "no" (spec 03 §8.2, no guessing).
 */
export function DeclarationSection({ assignment, onSaved }: { assignment: Assignment; onSaved: (a: Assignment) => void }) {
  const declaration = assignment.declaration;
  const can = (action: Assignment["declaration_actions"][number]) => assignment.declaration_actions.includes(action);
  const create = api.useMutation("post", "/api/v1/trainer-assignments/{assignment_id}/insurance-declarations");
  const confirm = api.useMutation("post", "/api/v1/insurance-declarations/{declaration_id}/confirm");
  const failure = create.error ?? confirm.error;

  if (!declaration && !can("create_declaration")) return null;  // locked until a contract exists

  return (
    <section className="mt-6 max-w-5xl space-y-4 rounded-lg border border-border bg-surface p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-base font-semibold text-primary">
          Декларация за осигурителен и данъчен статус
          {declaration && <span className="ml-2 text-sm font-normal text-muted">версия {declaration.version_no} · {STATUS_LABELS[declaration.status]}</span>}
        </h2>
        <div className="flex flex-wrap gap-2">
          {declaration && (
            <a href={`/api/v1/insurance-declarations/${declaration.id}/document`} download
              className="inline-flex items-center gap-2 rounded-md border border-primary px-3 py-1.5 text-sm font-medium text-primary hover:bg-primary-soft">
              <FileDown aria-hidden="true" className="size-4" /> Изтегли декларация (DOCX)
            </a>
          )}
          {can("create_declaration") && (
            <button type="button" disabled={create.isPending}
              onClick={() => create.mutate({ params: { path: { assignment_id: assignment.id } } }, { onSuccess: onSaved })}
              className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-white hover:bg-primary-hover disabled:opacity-60">
              {create.isPending ? "Създаване…" : declaration ? "Нова версия" : "Попълни декларация"}
            </button>
          )}
        </div>
      </div>

      {!declaration && <p className="text-sm text-muted">Попълва се преди първото плащане към обучителя.</p>}
      <FormError message={failure ? apiError(failure)?.message ?? "Действието не беше успешно." : null} />

      {declaration && (declaration.status === "DRAFT" && can("update_declaration")
        ? <DeclarationForm key={declaration.id} declaration={declaration} onSaved={onSaved} />
        : <DeclarationSummary declaration={declaration} />)}

      {declaration?.status === "DRAFT" && (
        <div className="flex flex-wrap items-start justify-between gap-4 border-t border-border pt-4">
          {assignment.declaration_blockers.length > 0 ? (
            <div className="text-sm text-warning">
              <p className="font-medium">За да се потвърди:</p>
              <ul className="ml-5 list-disc">
                {assignment.declaration_blockers.map((b, i) => (
                  <li key={i}>{BLOCKER_LABELS[b.code] ?? b.code}{b.month ? ` — ${monthLabel(b.month)}` : ""}</li>
                ))}
              </ul>
            </div>
          ) : <p className="text-sm text-success">Всички задължителни отговори са попълнени.</p>}
          {can("confirm_declaration") && (
            <button type="button" disabled={confirm.isPending}
              onClick={() => confirm.mutate({ params: { path: { declaration_id: declaration.id } } }, { onSuccess: onSaved })}
              className="rounded-md bg-success px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60">
              {confirm.isPending ? "Потвърждаване…" : "Потвърди декларацията"}
            </button>
          )}
        </div>
      )}
    </section>
  );
}

type FormState = Omit<Declaration, "id" | "version_no" | "status" | "months"> & { months: MonthState[] };
type MonthState = Omit<Month, "other_insurable_income"> & { other_insurable_income: string };

function DeclarationForm({ declaration, onSaved }: { declaration: Declaration; onSaved: (a: Assignment) => void }) {
  const [form, setForm] = useState<FormState>(() => ({
    ...declaration,
    months: declaration.months.map((m) => ({ ...m, other_insurable_income: m.other_insurable_income ?? "" })),
  }));
  const save = api.useMutation("patch", "/api/v1/insurance-declarations/{declaration_id}");
  const set = <K extends keyof FormState>(key: K, value: FormState[K]) => setForm({ ...form, [key]: value });
  const setMonth = (index: number, patch: Partial<MonthState>) =>
    setForm({ ...form, months: form.months.map((m, i) => (i === index ? { ...m, ...patch } : m)) });

  function submit() {
    const { months, ...answers } = form;
    save.mutate({
      params: { path: { declaration_id: declaration.id } },
      body: {
        ...answers,
        months: months.map((m) => ({
          period_month: m.period_month,
          insured_on_other_ground: m.insured_on_other_ground,
          other_ground_basis: m.other_ground_basis,
          other_income_known: m.other_income_known,
          other_insurable_income: m.other_insurable_income.trim() ? m.other_insurable_income.trim().replace(",", ".") : null,
          max_income_declared_reached: m.max_income_declared_reached,
        })),
      },
    }, { onSuccess: onSaved });
  }

  return (
    <div className="space-y-5 text-sm">
      <div className="grid gap-4 sm:grid-cols-2">
        <Labeled label="Дата на декларацията">
          <input type="date" value={form.declared_at ?? ""} onChange={(e) => set("declared_at", e.target.value || null)} className={INPUT} />
        </Labeled>
        <Labeled label="Място">
          <input value={form.declared_place ?? ""} maxLength={100} onChange={(e) => set("declared_place", e.target.value)} className={INPUT} />
        </Labeled>
      </div>

      <Question title="3. Самоосигуряващо се лице (КСО)" value={form.self_insured} onChange={(v) => set("self_insured", v)}>
        {form.self_insured && (
          <div className="grid gap-4 sm:grid-cols-2">
            <Labeled label="Основание / вид дейност">
              <input value={form.self_insured_basis ?? ""} onChange={(e) => set("self_insured_basis", e.target.value)} className={INPUT} />
            </Labeled>
            <Labeled label="В сила от">
              <input type="date" value={form.self_insured_from ?? ""} onChange={(e) => set("self_insured_from", e.target.value || null)} className={INPUT} />
            </Labeled>
          </div>
        )}
      </Question>

      <div>
        <h3 className="mb-2 font-medium">4. Осигуряване на друго основание по месеци</h3>
        <div className="overflow-x-auto rounded-md border border-border">
          <table className="w-full">
            <thead className="bg-canvas text-left text-xs uppercase tracking-wide text-muted">
              <tr>
                <th className="px-2 py-1.5">Месец</th><th className="px-2 py-1.5">Осигурен/а другаде</th>
                <th className="px-2 py-1.5">Основание</th><th className="px-2 py-1.5">Осиг. доход (EUR)</th>
                <th className="px-2 py-1.5">Достигнат максимум</th>
              </tr>
            </thead>
            <tbody>
              {form.months.map((m, i) => (
                <tr key={m.period_month} className="border-t border-border align-top">
                  <td className="whitespace-nowrap px-2 py-1.5 font-medium">{monthLabel(m.period_month)}</td>
                  <td className="px-2 py-1.5"><TriState value={m.insured_on_other_ground} label={`Осигурен/а другаде, ${monthLabel(m.period_month)}`}
                    onChange={(v) => setMonth(i, { insured_on_other_ground: v })} /></td>
                  <td className="px-2 py-1.5">
                    {m.insured_on_other_ground && (
                      <input value={m.other_ground_basis ?? ""} aria-label="Основание" placeholder="напр. трудов договор"
                        onChange={(e) => setMonth(i, { other_ground_basis: e.target.value })} className={`${INPUT} w-40`} />
                    )}
                  </td>
                  <td className="px-2 py-1.5">
                    {m.insured_on_other_ground && (
                      <div className="flex flex-col gap-1">
                        <input inputMode="decimal" aria-label="Осигурителен доход" placeholder="0.00"
                          disabled={m.other_income_known === false} value={m.other_insurable_income}
                          onChange={(e) => setMonth(i, { other_insurable_income: e.target.value, other_income_known: e.target.value.trim() ? true : null })}
                          className={`${INPUT} w-28 text-right disabled:opacity-50`} />
                        <label className="flex items-center gap-1 text-xs text-muted">
                          <input type="checkbox" checked={m.other_income_known === false}
                            onChange={(e) => setMonth(i, { other_income_known: e.target.checked ? false : null, other_insurable_income: "" })} />
                          неизвестен
                        </label>
                      </div>
                    )}
                  </td>
                  <td className="px-2 py-1.5">
                    {m.insured_on_other_ground && (
                      <TriState value={m.max_income_declared_reached} label="Достигнат максимален доход" unknownLabel="Неизвестно"
                        onChange={(v) => setMonth(i, { max_income_declared_reached: v })} />
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <Question title="5. Отпусната пенсия" value={form.pensioner} onChange={(v) => set("pensioner", v)}>
        {form.pensioner && (
          <div className="grid gap-4 sm:grid-cols-2">
            <Labeled label="Дата на отпускане (ако е нужна)">
              <input type="date" value={form.pension_granted_on ?? ""} onChange={(e) => set("pension_granted_on", e.target.value || null)} className={INPUT} />
            </Labeled>
            <Labeled label="Желае осигуряване за ДОО (когато законът допуска избор)">
              <TriState value={form.pensioner_insurance_opt_in} label="Осигуряване за ДОО" unknownLabel="Не е приложимо"
                onChange={(v) => set("pensioner_insurance_opt_in", v)} />
            </Labeled>
          </div>
        )}
      </Question>

      <Question title="6. Авансов данък за доход през IV тримесечие (само когато е приложимо)"
        value={form.q4_withholding_requested} onChange={(v) => set("q4_withholding_requested", v)}
        yesLabel="Желае удържане" noLabel="Не желае" unknownLabel="Не е приложимо" />

      <Question title="7. Намалена работоспособност 50% и над 50% (без диагноза)"
        value={form.reduced_work_capacity} onChange={(v) => set("reduced_work_capacity", v)}
        yesLabel="Декларира" noLabel="Не декларира" unknownLabel="Не е попълнено" />

      <FormError message={save.error ? apiError(save.error)?.message ?? "Декларацията не можа да бъде запазена." : null} />
      <button type="button" onClick={submit} disabled={save.isPending}
        className="rounded-md border border-primary px-4 py-1.5 font-medium text-primary hover:bg-primary-soft disabled:opacity-60">
        {save.isPending ? "Запазване…" : "Запази"}
      </button>
    </div>
  );
}

function DeclarationSummary({ declaration: d }: { declaration: Declaration }) {
  return (
    <div className="space-y-4 text-sm">
      <dl className="grid grid-cols-[16rem_1fr] gap-x-6 gap-y-2">
        <dt className="text-muted">Дата / място</dt><dd>{formatDate(d.declared_at)} · {d.declared_place ?? "—"}</dd>
        <dt className="text-muted">Самоосигуряващо се лице</dt><dd>{yesNo(d.self_insured)}{d.self_insured && d.self_insured_basis ? ` — ${d.self_insured_basis}` : ""}</dd>
        <dt className="text-muted">Отпусната пенсия</dt><dd>{yesNo(d.pensioner)}{d.pensioner ? `; ДОО: ${yesNo(d.pensioner_insurance_opt_in, "не е приложимо")}` : ""}</dd>
        <dt className="text-muted">Авансов данък IV трим.</dt><dd>{yesNo(d.q4_withholding_requested, "не е приложимо")}</dd>
        <dt className="text-muted">Намалена работоспособност</dt><dd>{yesNo(d.reduced_work_capacity, "не е декларирана")}</dd>
      </dl>
      <table className="w-full">
        <thead className="text-left text-xs uppercase tracking-wide text-muted">
          <tr><th className="py-1">Месец</th><th className="py-1">Осигурен/а другаде</th><th className="py-1">Основание</th>
            <th className="py-1 text-right">Осиг. доход</th><th className="py-1 pl-4">Максимум</th></tr>
        </thead>
        <tbody>
          {d.months.map((m) => (
            <tr key={m.period_month} className="border-t border-border">
              <td className="py-1.5">{monthLabel(m.period_month)}</td>
              <td className="py-1.5">{yesNo(m.insured_on_other_ground)}</td>
              <td className="py-1.5">{m.other_ground_basis ?? "—"}</td>
              <td className="py-1.5 text-right tabular-nums">
                {m.insured_on_other_ground ? (m.other_income_known === false ? "неизвестен" : formatMoney(m.other_insurable_income, "EUR")) : "—"}
              </td>
              <td className="py-1.5 pl-4">{m.insured_on_other_ground ? yesNo(m.max_income_declared_reached, "неизвестно") : "—"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

const INPUT = "rounded-md border border-border bg-surface px-2 py-1";

function Labeled({ label, children }: { label: string; children: React.ReactNode }) {
  return <label className="block space-y-1"><span className="block text-muted">{label}</span>{children}</label>;
}

/** A yes / no question; "—" (null) means not answered. */
function Question({ title, value, onChange, yesLabel = "Да", noLabel = "Не", unknownLabel = "—", children }: {
  title: string; value: Answer; onChange: (v: Answer) => void;
  yesLabel?: string; noLabel?: string; unknownLabel?: string; children?: React.ReactNode;
}) {
  return (
    <fieldset className="space-y-2">
      <legend className="mb-1 font-medium">{title}</legend>
      <TriState value={value} onChange={onChange} label={title} yesLabel={yesLabel} noLabel={noLabel} unknownLabel={unknownLabel} />
      {children}
    </fieldset>
  );
}

function TriState({ value, onChange, label, yesLabel = "Да", noLabel = "Не", unknownLabel = "—" }: {
  value: Answer; onChange: (v: Answer) => void; label: string; yesLabel?: string; noLabel?: string; unknownLabel?: string;
}) {
  const current = value === true ? "yes" : value === false ? "no" : "";
  return (
    <select aria-label={label} value={current} className={INPUT}
      onChange={(e) => onChange(e.target.value === "yes" ? true : e.target.value === "no" ? false : null)}>
      <option value="">{unknownLabel}</option>
      <option value="yes">{yesLabel}</option>
      <option value="no">{noLabel}</option>
    </select>
  );
}

function yesNo(value: Answer, unknown = "—") {
  return value === true ? "Да" : value === false ? "Не" : unknown;
}

/** "2026-11-01" → "11.2026". Display only. */
function monthLabel(isoMonth: string) {
  const [year, month] = isoMonth.split("-");
  return `${month}.${year}`;
}
