"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import { useState, type FormEvent } from "react";

import { Field, FormError, inputClass } from "@/components/forms/Field";
import { api } from "@/lib/api-client/client";
import { apiError, fieldErrors } from "@/lib/api-client/errors";

import { CoursePicker, ParticipantPicker, PayerPicker, type Option } from "./Pickers";

/**
 * Step 1 of enrolling: course + participant + who pays. Creates a DRAFT; price and plan follow.
 * Opened from a course (?course_id=, course fixed), from a participant (?participant_id=, pick the course)
 * or from the enrollments list (pick both).
 */
export function EnrollmentCreateForm() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const params = useSearchParams();
  const fixedCourseId = params.get("course_id") ?? "";
  const preselectedParticipant = params.get("participant_id");

  const course = api.useQuery("get", "/api/v1/courses/{course_id}", { params: { path: { course_id: fixedCourseId } } },
    { enabled: !!fixedCourseId });
  const [pickedCourse, setPickedCourse] = useState<Option | null>(null);
  const courseId = fixedCourseId || pickedCourse?.id || "";
  const preselected = api.useQuery("get", "/api/v1/participants/{participant_id}",
    { params: { path: { participant_id: preselectedParticipant ?? "" } } }, { enabled: !!preselectedParticipant });

  const [participant, setParticipant] = useState<Option | null>(null);
  const [payerMode, setPayerMode] = useState<"SELF" | "EXTERNAL">("SELF");
  const [payer, setPayer] = useState<Option | null>(null);
  const [newPayer, setNewPayer] = useState<{ display_name: string; phone: string; email: string } | null>(null);

  const createPayer = api.useMutation("post", "/api/v1/payers");
  const create = api.useMutation("post", "/api/v1/enrollments");

  const chosenParticipant = participant
    ?? (preselected.data ? { id: preselected.data.id, label: preselected.data.full_name, hint: preselected.data.code } : null);

  function saveNewPayer() {
    if (!newPayer) return;
    createPayer.mutate(
      { body: { type: "PERSON", display_name: newPayer.display_name, phone: newPayer.phone || null, email: newPayer.email || null } },
      {
        onSuccess: (created) => {
          setPayer({ id: created.id, label: created.display_name, hint: created.phone ?? created.email });
          setNewPayer(null);
          queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/payers"] });
        },
      },
    );
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    create.mutate(
      {
        body: {
          course_id: courseId,
          participant_id: chosenParticipant?.id ?? "",
          payer_mode: payerMode,
          payer_id: payerMode === "EXTERNAL" ? payer?.id ?? null : null,
          invoice_requested: false,
        },
      },
      {
        onSuccess: (enrollment) => {
          queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/enrollments"] });
          router.push(`/enrollments/${enrollment.id}`);
        },
      },
    );
  }

  const errors = fieldErrors(create.error);
  const failure = apiError(create.error);
  const otherError = failure && Object.keys(errors).length === 0
    ? ({
        ALREADY_ENROLLED: "Курсистът вече е записан в този курс.",
        COURSE_NOT_OPEN: "Курсът не приема записвания (трябва да е „Отворен“ или „Активен“).",
        PAYER_REQUIRED: "Изберете кой плаща.",
      } as Record<string, string>)[failure.code] ?? failure.message
    : null;
  // After creating a new participant, come back here with the same course.
  const back = courseId ? `/enrollments/new?course_id=${courseId}` : "/enrollments/new";
  const newParticipantHref = `/participants/new?next=${encodeURIComponent(back)}`;
  const cancelHref = fixedCourseId ? `/courses/${fixedCourseId}`
    : preselectedParticipant ? `/participants/${preselectedParticipant}` : "/enrollments";

  return (
    <form onSubmit={onSubmit} noValidate className="max-w-2xl space-y-6 rounded-lg border border-border bg-surface p-6">
      {fixedCourseId ? (
        <p className="text-sm">
          Курс: <strong>{course.data ? `${course.data.code} ${course.data.name}` : "…"}</strong>
        </p>
      ) : (
        <CoursePicker selected={pickedCourse} onSelect={setPickedCourse} error={errors.course_id} />
      )}

      <div className="space-y-2">
        <ParticipantPicker selected={chosenParticipant} onSelect={setParticipant} error={errors.participant_id} />
        {!chosenParticipant && (
          <Link href={newParticipantHref} className="text-sm text-primary hover:underline">+ Нов курсист</Link>
        )}
      </div>

      <fieldset className="space-y-2">
        <legend className="text-sm font-medium">Кой плаща?</legend>
        <label className="flex items-center gap-2 text-sm">
          <input type="radio" name="payer_mode" checked={payerMode === "SELF"} onChange={() => setPayerMode("SELF")} />
          Курсистът
        </label>
        <label className="flex items-center gap-2 text-sm">
          <input type="radio" name="payer_mode" checked={payerMode === "EXTERNAL"} onChange={() => setPayerMode("EXTERNAL")} />
          Друго лице (напр. родител)
        </label>
      </fieldset>

      {payerMode === "EXTERNAL" && !newPayer && (
        <div className="space-y-2">
          <PayerPicker selected={payer} onSelect={setPayer} error={errors.payer_id} />
          {!payer && (
            <button type="button" onClick={() => setNewPayer({ display_name: "", phone: "", email: "" })}
              className="text-sm text-primary hover:underline">+ Нов платец</button>
          )}
        </div>
      )}

      {payerMode === "EXTERNAL" && newPayer && (
        <div className="space-y-3 rounded-md border border-border bg-canvas p-4">
          <Field id="payer_name" label="Име на платеца" error={fieldErrors(createPayer.error).display_name}>
            <input id="payer_name" value={newPayer.display_name} placeholder="напр. Мария Петрова (майка)"
              onChange={(e) => setNewPayer({ ...newPayer, display_name: e.target.value })} className={inputClass()} />
          </Field>
          <div className="grid gap-3 sm:grid-cols-2">
            <Field id="payer_phone" label="Телефон (по избор)">
              <input id="payer_phone" type="tel" value={newPayer.phone}
                onChange={(e) => setNewPayer({ ...newPayer, phone: e.target.value })} className={inputClass()} />
            </Field>
            <Field id="payer_email" label="Имейл (по избор)" error={fieldErrors(createPayer.error).email}>
              <input id="payer_email" type="email" value={newPayer.email}
                onChange={(e) => setNewPayer({ ...newPayer, email: e.target.value })} className={inputClass()} />
            </Field>
          </div>
          <div className="flex gap-3">
            <button type="button" onClick={saveNewPayer} disabled={!newPayer.display_name.trim() || createPayer.isPending}
              className="rounded-md bg-primary px-3 py-1.5 text-sm font-medium text-white disabled:opacity-60">Запази платеца</button>
            <button type="button" onClick={() => setNewPayer(null)} className="rounded-md border border-border px-3 py-1.5 text-sm">Отказ</button>
          </div>
        </div>
      )}

      <FormError message={otherError} />

      <div className="flex gap-3">
        <button type="submit"
          disabled={create.isPending || !courseId || !chosenParticipant || (payerMode === "EXTERNAL" && !payer)}
          className="rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover disabled:opacity-60">
          {create.isPending ? "Записване…" : "Продължи към цената"}
        </button>
        <button type="button" onClick={() => router.push(cancelHref)} className="rounded-md border border-border px-4 py-2">Отказ</button>
      </div>
    </form>
  );
}
