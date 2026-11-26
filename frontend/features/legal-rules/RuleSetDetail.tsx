"use client";

import { useQueryClient } from "@tanstack/react-query";
import { Lock } from "lucide-react";
import { useRouter } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Loading } from "@/components/feedback/Loading";
import { Field, FormError, inputClass } from "@/components/forms/Field";
import { PageHeader } from "@/components/shell/PageHeader";
import { api } from "@/lib/api-client/client";
import { apiError } from "@/lib/api-client/errors";
import type { components } from "@/lib/api-client/schema";
import { formatDate, formatMoney, formatPercent } from "@/lib/formatting";

import { fractionToPercent, percentToFraction } from "./percent";
import { COHORT_LABELS, RULE_SET_STATUS_LABELS, RULE_SET_STATUS_TONES } from "./status";

type RuleSet = components["schemas"]["LegalRuleSetDetail"];
type Parameters = components["schemas"]["LegalRuleParameters"];

export function RuleSetDetail({ ruleSetId }: { ruleSetId: string }) {
  const params = { params: { path: { rule_set_id: ruleSetId } } };
  const { data, error, isPending } = api.useQuery("get", "/api/v1/legal-rule-sets/{rule_set_id}", params);
  if (isPending) return <Loading page />;
  if (error || !data) return <p className="text-danger" role="alert">Правилата не можаха да се заредят.</p>;
  return <Detail key={data.lock_version} ruleSet={data} queryParams={params} />;
}

function Detail({ ruleSet, queryParams }: { ruleSet: RuleSet; queryParams: object }) {
  const router = useRouter();
  const queryClient = useQueryClient();
  const newVersion = api.useMutation("post", "/api/v1/legal-rule-sets/{rule_set_id}/new-version");
  const activate = api.useMutation("post", "/api/v1/legal-rule-sets/{rule_set_id}/activate");
  const path = { rule_set_id: ruleSet.id };
  const can = (action: RuleSet["allowed_actions"][number]) => ruleSet.allowed_actions.includes(action);
  const failure = apiError(newVersion.error ?? activate.error);

  function refresh(updated: RuleSet) {
    queryClient.setQueryData(["get", "/api/v1/legal-rule-sets/{rule_set_id}", queryParams], updated);
    queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/legal-rule-sets"] });
  }

  return (
    <>
      <PageHeader
        title={`${ruleSet.code} · версия ${ruleSet.version_no}`}
        breadcrumbs={["Правни правила", ruleSet.code]}
        actions={<>
          {can("new_version") && (
            <button type="button" disabled={newVersion.isPending}
              onClick={() => newVersion.mutate({ params: { path } }, {
                onSuccess: (draft) => {
                  queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/legal-rule-sets"] });
                  router.push(`/legal-rules/${draft.id}`);
                },
              })}
              className="rounded-md border border-primary px-4 py-2 font-medium text-primary hover:bg-primary-soft disabled:opacity-60">
              {newVersion.isPending ? "Създаване…" : "Нова версия"}
            </button>
          )}
          {can("activate") && (
            <button type="button" disabled={activate.isPending}
              onClick={() => activate.mutate({ params: { path } }, { onSuccess: refresh })}
              className="rounded-md bg-success px-4 py-2 font-medium text-white hover:opacity-90 disabled:opacity-60">
              {activate.isPending ? "Активиране…" : "Активирай"}
            </button>
          )}
        </>}
      />
      <FormError message={failure?.message ?? null} />

      <dl className="mb-6 grid max-w-3xl grid-cols-[12rem_1fr] gap-x-6 gap-y-2 rounded-lg border border-border bg-surface p-6 text-sm">
        <dt className="text-muted">Статус</dt>
        <dd><span className={`rounded border px-2 py-0.5 text-xs ${RULE_SET_STATUS_TONES[ruleSet.status]}`}>
          {RULE_SET_STATUS_LABELS[ruleSet.status]}</span></dd>
        <dt className="text-muted">Период</dt>
        <dd>{formatDate(ruleSet.valid_from)} – {ruleSet.valid_to ? formatDate(ruleSet.valid_to) : "без край"}</dd>
        {ruleSet.activated_at && <><dt className="text-muted">Активирана на</dt><dd>{formatDate(ruleSet.activated_at)}</dd></>}
        <dt className="text-muted">Контролна сума</dt><dd className="truncate font-mono text-xs">{ruleSet.checksum}</dd>
      </dl>

      {can("update") ? <EditForm ruleSet={ruleSet} onSaved={refresh} /> : <ReadOnly ruleSet={ruleSet} />}
    </>
  );
}

function ReadOnly({ ruleSet }: { ruleSet: RuleSet }) {
  const p = ruleSet.parameters;
  return (
    <section className="max-w-3xl space-y-4 rounded-lg border border-border bg-surface p-6">
      {ruleSet.status !== "DRAFT" && (
        <p className="flex items-center gap-2 text-sm text-muted">
          <Lock aria-hidden="true" className="size-4" />
          Тази версия е заключена. За промяна създайте нова версия.
        </p>
      )}
      <dl className="grid grid-cols-[18rem_1fr] gap-x-6 gap-y-2 text-sm">
        <dt className="text-muted">Нормативно признати разходи</dt><dd>{formatPercent(fractionToPercent(p.recognized_expense_rate))}</dd>
        <dt className="text-muted">Авансов данък</dt><dd>{formatPercent(fractionToPercent(p.advance_tax_rate))}</dd>
        <dt className="text-muted">Минимална работна заплата</dt><dd>{formatMoney(p.min_monthly_wage, "EUR")}</dd>
        <dt className="text-muted">Максимален осигурителен доход</dt><dd>{formatMoney(p.max_monthly_insurable_income, "EUR")}</dd>
      </dl>
      <table className="w-full text-sm">
        <thead className="text-left text-xs text-muted">
          <tr><th className="py-1">Осигуровка</th><th>За кого</th><th className="text-right">Лице</th><th className="text-right">Възложител</th></tr>
        </thead>
        <tbody>
          {p.components.map((c) => (
            <tr key={`${c.code}-${c.cohort}`} className="border-t border-border">
              <td className="py-1.5">{c.label}</td>
              <td>{COHORT_LABELS[c.cohort] ?? c.cohort}</td>
              <td className="text-right tabular-nums">{formatPercent(fractionToPercent(c.person_rate))}</td>
              <td className="text-right tabular-nums">{formatPercent(fractionToPercent(c.payer_rate))}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {ruleSet.source_notes && (
        <div>
          <h3 className="mb-1 text-sm font-medium">Източници</h3>
          <p className="whitespace-pre-line text-xs text-muted">{ruleSet.source_notes}</p>
        </div>
      )}
    </section>
  );
}

type FormComponent = Parameters["components"][number];

function EditForm({ ruleSet, onSaved }: { ruleSet: RuleSet; onSaved: (r: RuleSet) => void }) {
  const p = ruleSet.parameters;
  const [validFrom, setValidFrom] = useState(ruleSet.valid_from);
  const [validTo, setValidTo] = useState(ruleSet.valid_to ?? "");
  const [expense, setExpense] = useState(fractionToPercent(p.recognized_expense_rate));
  const [tax, setTax] = useState(fractionToPercent(p.advance_tax_rate));
  const [minWage, setMinWage] = useState(p.min_monthly_wage);
  const [maxIncome, setMaxIncome] = useState(p.max_monthly_insurable_income);
  const [components, setComponents] = useState<FormComponent[]>(p.components.map((c) => ({
    ...c, person_rate: fractionToPercent(c.person_rate), payer_rate: fractionToPercent(c.payer_rate),
  })));
  const [notes, setNotes] = useState(ruleSet.source_notes ?? "");
  const [saved, setSaved] = useState(false);
  const save = api.useMutation("patch", "/api/v1/legal-rule-sets/{rule_set_id}");
  const failure = apiError(save.error);
  const fields = (failure?.details?.fields ?? {}) as Record<string, string>;

  function setComponent(index: number, change: Partial<FormComponent>) {
    setComponents(components.map((c, i) => (i === index ? { ...c, ...change } : c)));
    setSaved(false);
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const money = (v: string) => v.trim().replace(",", ".");
    save.mutate({ params: { path: { rule_set_id: ruleSet.id } }, body: {
      valid_from: validFrom,
      valid_to: validTo || null,
      source_notes: notes,
      parameters: {
        recognized_expense_rate: percentToFraction(expense),
        advance_tax_rate: percentToFraction(tax),
        min_monthly_wage: money(minWage),
        max_monthly_insurable_income: money(maxIncome),
        rounding: p.rounding,
        components: components.map((c) => ({
          ...c, person_rate: percentToFraction(c.person_rate), payer_rate: percentToFraction(c.payer_rate),
        })),
      },
    } }, { onSuccess: (updated) => { onSaved(updated); setSaved(true); } });
  }

  return (
    <form onSubmit={submit} noValidate className="max-w-3xl space-y-5 rounded-lg border border-border bg-surface p-6">
      <p className="text-sm text-muted">Чернова: може да се променя. Влиза в сила, когато счетоводителят я активира.</p>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="valid_from" label="В сила от"><input id="valid_from" type="date" value={validFrom}
          onChange={(e) => setValidFrom(e.target.value)} className={inputClass()} /></Field>
        <Field id="valid_to" label="В сила до (празно = без край)"><input id="valid_to" type="date" value={validTo}
          onChange={(e) => setValidTo(e.target.value)} className={inputClass()} /></Field>
        <Field id="expense" label="Нормативно признати разходи (%)" error={fields.recognized_expense_rate}>
          <input id="expense" inputMode="decimal" value={expense} onChange={(e) => setExpense(e.target.value)}
            className={inputClass(fields.recognized_expense_rate)} /></Field>
        <Field id="tax" label="Авансов данък (%)" error={fields.advance_tax_rate}>
          <input id="tax" inputMode="decimal" value={tax} onChange={(e) => setTax(e.target.value)}
            className={inputClass(fields.advance_tax_rate)} /></Field>
        <Field id="min_wage" label="Минимална работна заплата (EUR)" error={fields.min_monthly_wage}>
          <input id="min_wage" inputMode="decimal" value={minWage} onChange={(e) => setMinWage(e.target.value)}
            className={inputClass(fields.min_monthly_wage)} /></Field>
        <Field id="max_income" label="Максимален осигурителен доход (EUR)" error={fields.max_monthly_insurable_income}>
          <input id="max_income" inputMode="decimal" value={maxIncome} onChange={(e) => setMaxIncome(e.target.value)}
            className={inputClass(fields.max_monthly_insurable_income)} /></Field>
      </div>

      <fieldset className="space-y-2">
        <legend className="text-sm font-medium">Осигуровки (% от осигурителния доход)</legend>
        {components.map((c, index) => (
          <div key={`${c.code}-${index}`} className="grid gap-3 sm:grid-cols-[1fr_10rem_7rem_7rem]">
            <Field id={`label_${index}`} label="Наименование" error={fields[`components.${index}.label`]}>
              <input id={`label_${index}`} value={c.label} onChange={(e) => setComponent(index, { label: e.target.value })}
                className={inputClass()} /></Field>
            <Field id={`cohort_${index}`} label="За кого">
              <select id={`cohort_${index}`} value={c.cohort}
                onChange={(e) => setComponent(index, { cohort: e.target.value as FormComponent["cohort"] })}
                className={inputClass()}>
                {Object.entries(COHORT_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
              </select></Field>
            <Field id={`person_${index}`} label="Лице (%)" error={fields[`components.${index}.person_rate`]}>
              <input id={`person_${index}`} inputMode="decimal" value={c.person_rate}
                onChange={(e) => setComponent(index, { person_rate: e.target.value })} className={inputClass()} /></Field>
            <Field id={`payer_${index}`} label="Възложител (%)" error={fields[`components.${index}.payer_rate`]}>
              <input id={`payer_${index}`} inputMode="decimal" value={c.payer_rate}
                onChange={(e) => setComponent(index, { payer_rate: e.target.value })} className={inputClass()} /></Field>
          </div>
        ))}
      </fieldset>

      <Field id="source_notes" label="Източници и бележки">
        <textarea id="source_notes" rows={4} value={notes} onChange={(e) => setNotes(e.target.value)} className={inputClass()} />
      </Field>

      <FormError message={failure && Object.keys(fields).length === 0 ? failure.message : null} />
      <div className="flex items-center gap-3">
        <button type="submit" disabled={save.isPending}
          className="rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover disabled:opacity-60">
          {save.isPending ? "Запазване…" : "Запази"}
        </button>
        {saved && <span role="status" className="text-sm text-success">Запазено.</span>}
      </div>
    </form>
  );
}
