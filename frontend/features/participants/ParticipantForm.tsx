"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Field, FormError, inputClass } from "@/components/forms/Field";
import { api } from "@/lib/api-client/client";
import { apiError, fieldErrors } from "@/lib/api-client/errors";
import { safeNextPath } from "@/lib/auth/redirect";

/** Create a participant. With ?next=… (e.g. from an enrollment form) it returns there with ?participant_id=. */
export function ParticipantForm() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const next = useSearchParams().get("next");
  const create = api.useMutation("post", "/api/v1/participants");
  const [values, setValues] = useState({ first_name: "", last_name: "", email: "", phone: "" });

  function set(field: keyof typeof values) {
    return (e: { target: { value: string } }) => setValues({ ...values, [field]: e.target.value });
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    create.mutate(
      { body: { ...values, email: values.email || null, phone: values.phone || null } },
      {
        onSuccess: (participant) => {
          queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/participants"] });
          if (next) {
            const target = safeNextPath(next);
            router.push(`${target}${target.includes("?") ? "&" : "?"}participant_id=${participant.id}`);
          } else {
            router.push(`/participants/${participant.id}`);
          }
        },
      },
    );
  }

  const errors = fieldErrors(create.error);
  const otherError = create.error && Object.keys(errors).length === 0
    ? apiError(create.error)?.message ?? "Курсистът не можа да бъде създаден." : null;

  return (
    <form onSubmit={onSubmit} noValidate className="max-w-2xl space-y-5 rounded-lg border border-border bg-surface p-6">
      <p className="text-sm text-muted">Кодът се генерира автоматично. Не въвеждайте ЕГН.</p>
      <div className="grid gap-5 sm:grid-cols-2">
        <Field id="first_name" label="Име" error={errors.first_name}>
          <input id="first_name" required maxLength={100} value={values.first_name} onChange={set("first_name")} className={inputClass(errors.first_name)} />
        </Field>
        <Field id="last_name" label="Фамилия" error={errors.last_name}>
          <input id="last_name" required maxLength={100} value={values.last_name} onChange={set("last_name")} className={inputClass(errors.last_name)} />
        </Field>
        <Field id="email" label="Имейл (по избор)" error={errors.email}>
          <input id="email" type="email" value={values.email} onChange={set("email")} className={inputClass(errors.email)} />
        </Field>
        <Field id="phone" label="Телефон (по избор)" error={errors.phone}>
          <input id="phone" type="tel" maxLength={32} value={values.phone} onChange={set("phone")} className={inputClass(errors.phone)} />
        </Field>
      </div>
      <FormError message={otherError} />
      <div className="flex gap-3">
        <button type="submit" disabled={create.isPending}
          className="rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover disabled:opacity-60">
          {create.isPending ? "Създаване…" : "Създай курсист"}
        </button>
        <button type="button" onClick={() => router.back()} className="rounded-md border border-border px-4 py-2">Отказ</button>
      </div>
    </form>
  );
}
