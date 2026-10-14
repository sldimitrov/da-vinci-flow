"use client";

import { useState, type FormEvent } from "react";

import { Field, FormError, inputClass } from "@/components/forms/Field";
import { apiError, fieldErrors } from "@/lib/api-client/errors";
import type { components } from "@/lib/api-client/schema";

type Trainer = components["schemas"]["TrainerDetail"];
export type TrainerValues = {
  first_name: string; middle_name: string; last_name: string; address: string; email: string; phone: string;
};

/** Trainer master data, for both creating and editing. The parent owns the mutation. */
export function TrainerForm({ initial, submitLabel, pendingLabel, isPending, error, fallbackError, onSubmit, onCancel }: {
  initial?: Trainer;
  submitLabel: string;
  pendingLabel: string;
  isPending: boolean;
  error: unknown;
  fallbackError: string;
  onSubmit: (values: TrainerValues) => void;
  onCancel: () => void;
}) {
  const [values, setValues] = useState<TrainerValues>({
    first_name: initial?.first_name ?? "",
    middle_name: initial?.middle_name ?? "",
    last_name: initial?.last_name ?? "",
    address: initial?.address ?? "",
    email: initial?.email ?? "",
    phone: initial?.phone ?? "",
  });

  function set(field: keyof TrainerValues) {
    return (e: { target: { value: string } }) => setValues({ ...values, [field]: e.target.value });
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    onSubmit(values);
  }

  const errors = fieldErrors(error);
  const otherError = error && Object.keys(errors).length === 0 ? apiError(error)?.message ?? fallbackError : null;

  return (
    <form onSubmit={submit} noValidate className="max-w-2xl space-y-5 rounded-lg border border-border bg-surface p-6">
      <p className="text-sm text-muted">Кодът се генерира автоматично. ЕГН и IBAN не се въвеждат в тази версия.</p>
      <div className="grid gap-5 sm:grid-cols-3">
        <Field id="first_name" label="Име" error={errors.first_name}>
          <input id="first_name" required maxLength={100} value={values.first_name} onChange={set("first_name")} className={inputClass(errors.first_name)} />
        </Field>
        <Field id="middle_name" label="Презиме (по избор)" error={errors.middle_name}>
          <input id="middle_name" maxLength={100} value={values.middle_name} onChange={set("middle_name")} className={inputClass(errors.middle_name)} />
        </Field>
        <Field id="last_name" label="Фамилия" error={errors.last_name}>
          <input id="last_name" required maxLength={100} value={values.last_name} onChange={set("last_name")} className={inputClass(errors.last_name)} />
        </Field>
      </div>
      <Field id="address" label="Адрес" error={errors.address}>
        <textarea id="address" required rows={2} value={values.address} onChange={set("address")} className={inputClass(errors.address)} />
      </Field>
      <div className="grid gap-5 sm:grid-cols-2">
        <Field id="email" label="Имейл (по избор)" error={errors.email}>
          <input id="email" type="email" value={values.email} onChange={set("email")} className={inputClass(errors.email)} />
        </Field>
        <Field id="phone" label="Телефон (по избор)" error={errors.phone}>
          <input id="phone" type="tel" maxLength={32} value={values.phone} onChange={set("phone")} className={inputClass(errors.phone)} />
        </Field>
      </div>
      <FormError message={otherError} />
      <div className="flex gap-3">
        <button type="submit" disabled={isPending}
          className="rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover disabled:opacity-60">
          {isPending ? pendingLabel : submitLabel}
        </button>
        <button type="button" onClick={onCancel} className="rounded-md border border-border px-4 py-2">Отказ</button>
      </div>
    </form>
  );
}

/** Form values → request body: empty optional fields are sent as null. */
export function toTrainerBody(values: TrainerValues) {
  return {
    ...values,
    middle_name: values.middle_name || null,
    email: values.email || null,
    phone: values.phone || null,
  };
}
