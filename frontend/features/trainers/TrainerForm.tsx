"use client";

import { useState, type FormEvent } from "react";

import { Field, FormError, inputClass } from "@/components/forms/Field";
import { apiError, fieldErrors } from "@/lib/api-client/errors";
import type { components } from "@/lib/api-client/schema";

type Trainer = components["schemas"]["TrainerDetail"];
type PersonalIdType = components["schemas"]["PersonalIdTypeEnum"];
export type TrainerValues = {
  first_name: string; middle_name: string; last_name: string; address: string; email: string; phone: string;
  personal_id_type: PersonalIdType; personal_id: string; payout_iban: string; birth_date: string;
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
    personal_id_type: initial?.personal_id_type ?? "EGN",
    // The full values never come back from the API: when editing these start empty and stay unchanged if left so.
    personal_id: "",
    payout_iban: "",
    birth_date: initial?.birth_date ?? "",
  });
  const editing = !!initial;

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
      <p className="text-sm text-muted">Кодът се генерира автоматично.</p>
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
      <fieldset className="space-y-4 rounded-md border border-border p-4">
        <legend className="px-1 text-sm font-medium">Лични данни за договора и плащането</legend>
        <p className="text-xs text-muted">
          Показват се само в документите (договор, декларация). В системата се виждат само последните 4 цифри.
          {editing && " Оставете празно, за да не се променят."}
        </p>
        <div className="grid gap-5 sm:grid-cols-[8rem_1fr_1.5fr]">
          <Field id="personal_id_type" label="Вид" error={errors.personal_id_type}>
            <select id="personal_id_type" value={values.personal_id_type} onChange={set("personal_id_type")}
              className={inputClass(errors.personal_id_type)}>
              <option value="EGN">ЕГН</option>
              <option value="LNCH">ЛНЧ</option>
            </select>
          </Field>
          <Field id="personal_id" label={values.personal_id_type === "LNCH" ? "ЛНЧ" : "ЕГН"} error={errors.personal_id}>
            <input id="personal_id" inputMode="numeric" autoComplete="off" maxLength={14} value={values.personal_id}
              placeholder={editing ? initial?.personal_id_masked ?? "липсва" : "10 цифри"}
              onChange={set("personal_id")} className={inputClass(errors.personal_id)} />
          </Field>
          <Field id="payout_iban" label="IBAN за плащане" error={errors.payout_iban}>
            <input id="payout_iban" autoComplete="off" maxLength={42} value={values.payout_iban}
              placeholder={editing ? initial?.payout_iban_masked ?? "липсва" : "BG.. .... .... .... .... .."}
              onChange={set("payout_iban")} className={inputClass(errors.payout_iban)} />
          </Field>
        </div>
        {values.personal_id_type === "LNCH" && (
          <Field id="birth_date" label="Дата на раждане (нужна за осигуровките; при ЕГН се взима от него)"
            error={errors.birth_date}>
            <input id="birth_date" type="date" value={values.birth_date} onChange={set("birth_date")}
              className={inputClass(errors.birth_date)} />
          </Field>
        )}
      </fieldset>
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
    // Only for an ЛНЧ; an ЕГН holds the birth date.
    birth_date: values.personal_id_type === "LNCH" ? values.birth_date || null : null,
  };
}

/** For an edit: drop the personal number and IBAN when left empty, so the stored values stay. */
export function toTrainerUpdateBody(values: TrainerValues) {
  const { personal_id, payout_iban, personal_id_type, ...rest } = toTrainerBody(values);
  return {
    ...rest,
    ...(personal_id ? { personal_id, personal_id_type } : {}),
    ...(payout_iban ? { payout_iban } : {}),
  };
}
