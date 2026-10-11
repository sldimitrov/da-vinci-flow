"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import { useState, type FormEvent, type ReactNode } from "react";

import { api } from "@/lib/api-client/client";
import { apiError, fieldErrors } from "@/lib/api-client/errors";

const DEFAULT_CURRENCY = "EUR";

export function CourseForm() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const create = api.useMutation("post", "/api/v1/courses");
  const [values, setValues] = useState({
    name: "",
    start_date: "",
    end_date: "",
    standard_price: "",
    currency: DEFAULT_CURRENCY,
    notes: "",
  });

  function set(field: keyof typeof values) {
    return (event: { target: { value: string } }) => setValues({ ...values, [field]: event.target.value });
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    create.mutate(
      {
        body: {
          name: values.name,
          start_date: values.start_date,
          end_date: values.end_date,
          // Decimal string; empty means "no default price".
          standard_price: values.standard_price.trim().replace(",", ".") || null,
          currency: values.currency,
          notes: values.notes || null,
        },
      },
      {
        onSuccess: (course) => {
          queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/courses"] });
          router.push(`/courses/${course.id}`);
        },
      },
    );
  }

  const errors = fieldErrors(create.error);
  const otherError = create.error && Object.keys(errors).length === 0
    ? apiError(create.error)?.message ?? "Курсът не можа да бъде създаден."
    : null;

  return (
    <form onSubmit={onSubmit} noValidate className="max-w-3xl space-y-5 rounded-lg border border-border bg-surface p-6">
      <p className="text-sm text-muted">
        Кодът (напр. CRS-2026-0001) се генерира автоматично. Новият курс е в статус „Чернова“.
      </p>

      <Field id="name" label="Наименование" error={errors.name}>
        <input id="name" required maxLength={255} value={values.name} onChange={set("name")} className={inputClass(errors.name)} />
      </Field>

      <div className="grid gap-5 sm:grid-cols-2">
        <Field id="start_date" label="Начало" error={errors.start_date}>
          <input id="start_date" type="date" required value={values.start_date} onChange={set("start_date")} className={inputClass(errors.start_date)} />
        </Field>
        <Field id="end_date" label="Край" error={errors.end_date}>
          <input id="end_date" type="date" required value={values.end_date} onChange={set("end_date")} className={inputClass(errors.end_date)} />
        </Field>
      </div>

      <div className="grid gap-5 sm:grid-cols-2">
        <Field id="standard_price" label="Стандартна цена (по избор)" error={errors.standard_price}>
          <input id="standard_price" inputMode="decimal" placeholder="0.00" value={values.standard_price} onChange={set("standard_price")} className={inputClass(errors.standard_price)} />
        </Field>
        <Field id="currency" label="Валута" error={errors.currency}>
          <input id="currency" required maxLength={3} value={values.currency} onChange={set("currency")} className={`${inputClass(errors.currency)} uppercase`} />
        </Field>
      </div>

      <Field id="notes" label="Бележки (по избор)" error={errors.notes}>
        <textarea id="notes" rows={3} value={values.notes} onChange={set("notes")} className={inputClass(errors.notes)} />
      </Field>

      {otherError && (
        <p role="alert" className="rounded-md border border-danger/30 bg-danger/5 px-3 py-2 text-sm text-danger">{otherError}</p>
      )}

      <div className="flex gap-3">
        <button type="submit" disabled={create.isPending}
          className="rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover disabled:opacity-60">
          {create.isPending ? "Създаване…" : "Създай курс"}
        </button>
        <button type="button" onClick={() => router.push("/courses")}
          className="rounded-md border border-border px-4 py-2">
          Отказ
        </button>
      </div>
    </form>
  );
}

function inputClass(error?: string) {
  return `w-full rounded-md border px-3 py-2 ${error ? "border-danger" : "border-border"}`;
}

function Field({ id, label, error, children }: { id: string; label: string; error?: string; children: ReactNode }) {
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-sm font-medium">{label}</label>
      {children}
      {error && <p id={`${id}-error`} className="text-sm text-danger">{error}</p>}
    </div>
  );
}
