"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useState, type FormEvent } from "react";

import { Loading } from "@/components/feedback/Loading";
import { Field, FormError, inputClass } from "@/components/forms/Field";
import { api } from "@/lib/api-client/client";
import { apiError, fieldErrors } from "@/lib/api-client/errors";
import type { components } from "@/lib/api-client/schema";

type Company = components["schemas"]["CompanyDetail"];

/** The company's details and who signs documents for it (contract 01, protocol 03). */
export function CompanySettings() {
  const { data: company, error, isPending } = api.useQuery("get", "/api/v1/company");

  if (isPending) return <Loading page />;
  if (error || !company) return <p className="text-danger" role="alert">Данните на фирмата не можаха да се заредят.</p>;

  return (
    <section className="max-w-3xl space-y-5 rounded-lg border border-border bg-surface p-6">
      <h2 className="text-base font-semibold text-primary">Фирма</h2>
      <dl className="grid grid-cols-[12rem_1fr] gap-x-6 gap-y-2 text-sm">
        <dt className="text-muted">Наименование</dt><dd>{company.legal_name}</dd>
        <dt className="text-muted">ЕИК</dt><dd className="font-mono">{company.eik}</dd>
        <dt className="text-muted">Седалище и адрес</dt><dd>{company.registered_address}</dd>
      </dl>
      <SignatoryForm key={company.id} company={company} />
    </section>
  );
}

function SignatoryForm({ company }: { company: Company }) {
  const queryClient = useQueryClient();
  const save = api.useMutation("patch", "/api/v1/company");
  const [values, setValues] = useState({
    representative_name: company.representative_name ?? "",
    representative_title: company.representative_title ?? "",
    signing_place: company.signing_place ?? "",
    notification_email: company.notification_email ?? "",
    trainer_fee_percent: company.trainer_fee_percent,
  });
  const [saved, setSaved] = useState(false);
  const set = (field: keyof typeof values) => (e: { target: { value: string } }) => {
    setValues({ ...values, [field]: e.target.value });
    setSaved(false);
  };

  function submit(event: FormEvent) {
    event.preventDefault();
    save.mutate({ body: { ...values, trainer_fee_percent: values.trainer_fee_percent.trim().replace(",", ".") } }, {
      onSuccess: (updated) => {
        queryClient.setQueryData(["get", "/api/v1/company"], updated);
        setSaved(true);
      },
    });
  }

  const errors = fieldErrors(save.error);
  const otherError = save.error && Object.keys(errors).length === 0
    ? apiError(save.error)?.message ?? "Промените не можаха да бъдат запазени." : null;

  return (
    <form onSubmit={submit} noValidate className="space-y-4 border-t border-border pt-5">
      <div>
        <h3 className="font-medium">Подписване на документи</h3>
        <p className="text-sm text-muted">Попълват се автоматично в договора с обучител и в протокола за приета работа.</p>
      </div>
      <fieldset disabled={!company.can_update || save.isPending} className="grid gap-4 sm:grid-cols-2">
        <Field id="representative_name" label="Представляващ (три имена)" error={errors.representative_name}>
          <input id="representative_name" maxLength={255} value={values.representative_name} onChange={set("representative_name")}
            className={inputClass(errors.representative_name)} />
        </Field>
        <Field id="representative_title" label="Длъжност" error={errors.representative_title}>
          <input id="representative_title" maxLength={100} placeholder="напр. Управител" value={values.representative_title}
            onChange={set("representative_title")} className={inputClass(errors.representative_title)} />
        </Field>
        <Field id="signing_place" label="Място на подписване" error={errors.signing_place}>
          <input id="signing_place" maxLength={100} placeholder="напр. Пловдив" value={values.signing_place}
            onChange={set("signing_place")} className={inputClass(errors.signing_place)} />
        </Field>
        <Field id="notification_email" label="E-mail за уведомления" error={errors.notification_email}>
          <input id="notification_email" type="email" value={values.notification_email} onChange={set("notification_email")}
            className={inputClass(errors.notification_email)} />
        </Field>
        <Field id="trainer_fee_percent" label="Дял на обучителите от получените плащания (%)"
          error={errors.trainer_fee_percent}>
          <input id="trainer_fee_percent" inputMode="decimal" value={values.trainer_fee_percent}
            onChange={set("trainer_fee_percent")} className={inputClass(errors.trainer_fee_percent)} />
        </Field>
        <p className="self-end pb-2 text-xs text-muted">
          Хонорарът на обучителите = получените плащания по курса × този процент × дела на обучителя.
        </p>
      </fieldset>
      <FormError message={otherError} />
      {company.can_update ? (
        <div className="flex items-center gap-3">
          <button type="submit" disabled={save.isPending}
            className="rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover disabled:opacity-60">
            {save.isPending ? "Запазване…" : "Запази"}
          </button>
          {saved && <span role="status" className="text-sm text-success">Запазено.</span>}
        </div>
      ) : <p className="text-sm text-muted">Само администратор може да променя тези данни.</p>}
    </form>
  );
}
