"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRouter, useSearchParams } from "next/navigation";
import { useDeferredValue, useState, type FormEvent } from "react";

import { Field, FormError, inputClass } from "@/components/forms/Field";
import { SearchPicker, type Option } from "@/components/forms/SearchPicker";
import { api } from "@/lib/api-client/client";
import { apiError, fieldErrors } from "@/lib/api-client/errors";
import { formatDate } from "@/lib/formatting";

type CourseOption = Option & { start_date: string; end_date: string };

/** New assignment. ?trainer_id= or ?course_id= (from the trainer or course page) pre-selects that side. */
export function AssignmentCreateForm() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const params = useSearchParams();
  const create = api.useMutation("post", "/api/v1/trainer-assignments");

  const presetTrainer = useTrainer(params.get("trainer_id"));
  const presetCourse = useCourse(params.get("course_id"));
  const [trainerChoice, setTrainer] = useState<Option | null | undefined>(undefined);
  const [courseChoice, setCourse] = useState<CourseOption | null | undefined>(undefined);
  // Until the user picks, the pre-selected trainer/course from the URL counts.
  const trainer = trainerChoice === undefined ? presetTrainer : trainerChoice;
  const course = courseChoice === undefined ? presetCourse : courseChoice;

  const [period, setPeriod] = useState<{ start: string; end: string } | null>(null);
  const [label, setLabel] = useState("");

  function chooseCourse(option: Option | null) {
    setCourse(option as CourseOption | null);
    setPeriod(null); // back to the new course's dates
  }

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!trainer || !course) return;
    create.mutate({
      body: {
        trainer_id: trainer.id,
        course_id: course.id,
        // Sent only when changed; the backend defaults to the course dates.
        ...(period ? { service_start_date: period.start, service_end_date: period.end } : {}),
        assignment_label: label.trim() || null,
      },
    }, {
      onSuccess: (assignment) => {
        queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/trainer-assignments"] });
        router.push(`/trainer-assignments/${assignment.id}`);
      },
    });
  }

  const errors = fieldErrors(create.error);
  const failure = apiError(create.error);
  const otherError = create.error && Object.keys(errors).length === 0
    ? CREATE_ERRORS[failure?.code ?? ""] ?? failure?.message ?? "Възлагането не можа да бъде създадено." : null;
  const start = period?.start ?? course?.start_date ?? "";
  const end = period?.end ?? course?.end_date ?? "";

  return (
    <form onSubmit={onSubmit} noValidate className="max-w-2xl space-y-5 rounded-lg border border-border bg-surface p-6">
      <TrainerPicker selected={trainer ?? null} onSelect={setTrainer} error={errors.trainer_id} />
      <CoursePicker selected={course ?? null} onSelect={chooseCourse} error={errors.course_id} />

      {course && (
        <div className="grid gap-5 sm:grid-cols-2">
          <Field id="service_start_date" label="Начало на услугата" error={errors.service_start_date}>
            <input id="service_start_date" type="date" value={start} min={course.start_date} max={course.end_date}
              onChange={(e) => setPeriod({ start: e.target.value, end })} className={inputClass(errors.service_start_date)} />
          </Field>
          <Field id="service_end_date" label="Край на услугата" error={errors.service_end_date}>
            <input id="service_end_date" type="date" value={end} min={course.start_date} max={course.end_date}
              onChange={(e) => setPeriod({ start, end: e.target.value })} className={inputClass(errors.service_end_date)} />
          </Field>
          <p className="text-xs text-muted sm:col-span-2">
            По подразбиране – датите на курса ({formatDate(course.start_date)} – {formatDate(course.end_date)}). Периодът трябва да е в тях.
          </p>
        </div>
      )}

      <Field id="assignment_label" label="Описание (по избор)" error={errors.assignment_label}>
        <input id="assignment_label" maxLength={255} value={label} onChange={(e) => setLabel(e.target.value)}
          placeholder="напр. Водещ обучител" className={inputClass(errors.assignment_label)} />
      </Field>

      <FormError message={otherError} />
      <div className="flex gap-3">
        <button type="submit" disabled={create.isPending || !trainer || !course}
          className="rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover disabled:opacity-60">
          {create.isPending ? "Създаване…" : "Създай възлагане"}
        </button>
        <button type="button" onClick={() => router.back()} className="rounded-md border border-border px-4 py-2">Отказ</button>
      </div>
    </form>
  );
}

/** Business-rule refusals (codes from the API), in plain language. */
const CREATE_ERRORS: Record<string, string> = {
  DUPLICATE_ACTIVE_ASSIGNMENT: "Този обучител вече е възложен на този курс.",
  TRAINER_NOT_ACTIVE: "Обучителят не е активен и не може да получи ново възлагане.",
  COURSE_NOT_ASSIGNABLE: "Курсът е анулиран или архивиран.",
  PERIOD_OUTSIDE_COURSE: "Периодът трябва да е в рамките на датите на курса.",
  PERIOD_END_BEFORE_START: "Краят на периода е преди началото.",
};

function useTrainer(id: string | null): Option | null {
  const { data } = api.useQuery("get", "/api/v1/trainers/{trainer_id}", { params: { path: { trainer_id: id ?? "" } } },
    { enabled: !!id });
  return data ? { id: data.id, label: data.full_name, hint: data.code } : null;
}

function useCourse(id: string | null): CourseOption | null {
  const { data } = api.useQuery("get", "/api/v1/courses/{course_id}", { params: { path: { course_id: id ?? "" } } },
    { enabled: !!id });
  return data ? courseOption(data) : null;
}

function courseOption(c: { id: string; code: string; name: string; start_date: string; end_date: string }): CourseOption {
  return { id: c.id, label: `${c.code} ${c.name}`, hint: `${formatDate(c.start_date)} – ${formatDate(c.end_date)}`,
    start_date: c.start_date, end_date: c.end_date };
}

function TrainerPicker({ selected, onSelect, error }: {
  selected: Option | null; onSelect: (option: Option | null) => void; error?: string;
}) {
  const [search, setSearch] = useState("");
  const deferred = useDeferredValue(search.trim());
  const { data, isPending } = api.useQuery("get", "/api/v1/trainers", {
    params: { query: { q: deferred || undefined, status: "ACTIVE", page_size: 20 } },
  });
  const options = (data?.items ?? []).map((t) => ({ id: t.id, label: t.full_name, hint: t.code }));
  return <SearchPicker id="trainer" label="Обучител" options={options} search={search} onSearch={setSearch}
    selected={selected} onSelect={onSelect} isPending={isPending} error={error} />;
}

function CoursePicker({ selected, onSelect, error }: {
  selected: Option | null; onSelect: (option: Option | null) => void; error?: string;
}) {
  const [search, setSearch] = useState("");
  const deferred = useDeferredValue(search.trim());
  const { data, isPending } = api.useQuery("get", "/api/v1/courses", {
    params: { query: { search: deferred || undefined, page_size: 20 } },
  });
  const options = (data?.items ?? [])
    .filter((c) => c.status !== "CANCELLED" && c.status !== "ARCHIVED")
    .map(courseOption);
  return <SearchPicker id="course" label="Курс" options={options} search={search} onSearch={setSearch}
    selected={selected} onSelect={onSelect} isPending={isPending} error={error} />;
}
