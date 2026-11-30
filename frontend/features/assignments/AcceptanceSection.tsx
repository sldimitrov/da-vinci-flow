"use client";

import { FileDown } from "lucide-react";
import { useState } from "react";

import { Field, FormError, inputClass } from "@/components/forms/Field";
import { api } from "@/lib/api-client/client";
import { apiError, fieldErrors } from "@/lib/api-client/errors";
import type { components } from "@/lib/api-client/schema";
import { formatDate } from "@/lib/formatting";

import { ACCEPTANCE_RESULT_LABELS } from "./status";

type Assignment = components["schemas"]["TrainerAssignmentDetail"];
type Result = components["schemas"]["AcceptanceFinalizeRequest"]["result"];

const RESULTS: Result[] = ["ACCEPTED", "ACCEPTED_WITH_REMARKS", "REJECTED"];

/** Acceptance of the completed work and protocol 03 (UC-B6). Shown once the work is completed. */
export function AcceptanceSection({ assignment, onSaved }: { assignment: Assignment; onSaved: (a: Assignment) => void }) {
  const acceptance = assignment.acceptance;
  const canStart = assignment.allowed_actions.includes("start_acceptance");
  const canFinalize = assignment.allowed_actions.includes("finalize_acceptance") && acceptance?.status === "DRAFT";
  const start = api.useMutation("post", "/api/v1/trainer-assignments/{assignment_id}/acceptances");
  const startFailure = start.error ? apiError(start.error)?.message ?? "Приемането не можа да започне." : null;

  if (!acceptance && !canStart) return null;

  return (
    <section className="max-w-3xl space-y-4 rounded-lg border border-border bg-surface p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-base font-semibold text-primary">Приемане на работата</h2>
        {acceptance && acceptance.status !== "DRAFT" && (
          // A plain link: the browser downloads the DOCX the backend fills in from the data.
          <a href={`/api/v1/acceptances/${acceptance.id}/document`} download
            className="inline-flex items-center gap-2 rounded-md border border-primary px-3 py-1.5 text-sm font-medium text-primary hover:bg-primary-soft">
            <FileDown aria-hidden="true" className="size-4" />
            Изтегли протокол (DOCX)
          </a>
        )}
      </div>

      {acceptance && acceptance.status !== "DRAFT" && (
        <dl className="grid grid-cols-[12rem_1fr] gap-x-6 gap-y-2 text-sm">
          <dt className="text-muted">Резултат</dt>
          <dd className={acceptance.status === "REJECTED" ? "text-danger" : "text-success"}>
            {ACCEPTANCE_RESULT_LABELS[acceptance.status]} (версия {acceptance.version_no})
          </dd>
          <dt className="text-muted">Дата на приемане</dt><dd>{formatDate(acceptance.acceptance_date)}</dd>
          {acceptance.delivered_volume && <><dt className="text-muted">Проведен обем</dt><dd>{acceptance.delivered_volume}</dd></>}
          {acceptance.activities && <><dt className="text-muted">Извършени дейности</dt><dd>{acceptance.activities}</dd></>}
          {acceptance.remarks && <><dt className="text-muted">Забележки</dt><dd>{acceptance.remarks}</dd></>}
        </dl>
      )}

      {canStart && (
        <div className="space-y-2">
          {acceptance?.status === "REJECTED" && (
            <p className="text-sm text-muted">Работата не беше приета. След корекциите започнете ново приемане.</p>
          )}
          <button type="button" disabled={start.isPending}
            onClick={() => start.mutate({ params: { path: { assignment_id: assignment.id } } }, { onSuccess: onSaved })}
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-hover disabled:opacity-60">
            {start.isPending ? "Започване…" : acceptance ? "Ново приемане" : "Приемане на работата"}
          </button>
          <FormError message={startFailure} />
        </div>
      )}

      {canFinalize && acceptance && <FinalizeForm acceptance={acceptance} onSaved={onSaved} />}
    </section>
  );
}

function FinalizeForm({ acceptance, onSaved }: { acceptance: NonNullable<Assignment["acceptance"]>;
  onSaved: (a: Assignment) => void }) {
  const [result, setResult] = useState<Result>("ACCEPTED");
  const [date, setDate] = useState(localToday());
  const [volume, setVolume] = useState(acceptance.delivered_volume ?? "");
  const [activities, setActivities] = useState(acceptance.activities ?? "");
  const [remarks, setRemarks] = useState("");
  const finalize = api.useMutation("post", "/api/v1/acceptances/{acceptance_id}/finalize");
  const errors = fieldErrors(finalize.error);
  const failure = finalize.error && Object.keys(errors).length === 0
    ? apiError(finalize.error)?.message ?? "Приемането не можа да бъде финализирано." : null;
  const needsRemarks = result !== "ACCEPTED";

  return (
    <form className="space-y-4 border-t border-border pt-4" noValidate onSubmit={(e) => {
      e.preventDefault();
      finalize.mutate({ params: { path: { acceptance_id: acceptance.id } }, body: {
        result, acceptance_date: date, delivered_volume: volume, activities, remarks,
      } }, { onSuccess: onSaved });
    }}>
      <Field id="delivered_volume" label="Реално проведен обем (часове / занятия / модули)" error={errors.delivered_volume}>
        <input id="delivered_volume" value={volume} maxLength={2000} onChange={(e) => setVolume(e.target.value)}
          placeholder="напр. 32 учебни часа, 16 занятия" className={inputClass(errors.delivered_volume)} />
      </Field>
      <Field id="activities" label="Извършени дейности, предадени материали, доказателства" error={errors.activities}>
        <textarea id="activities" rows={3} value={activities} maxLength={4000} onChange={(e) => setActivities(e.target.value)}
          className={inputClass(errors.activities)} />
      </Field>
      <fieldset className="space-y-1 text-sm">
        <legend className="mb-1 font-medium">Резултат</legend>
        {RESULTS.map((value) => (
          <label key={value} className="flex items-center gap-2">
            <input type="radio" name="result" value={value} checked={result === value} onChange={() => setResult(value)} />
            {ACCEPTANCE_RESULT_LABELS[value]}
          </label>
        ))}
      </fieldset>
      {needsRemarks && (
        <Field id="remarks" label={result === "REJECTED" ? "Необходими корекции и срок" : "Забележки"} error={errors.remarks}>
          <textarea id="remarks" rows={3} value={remarks} maxLength={4000} onChange={(e) => setRemarks(e.target.value)}
            className={inputClass(errors.remarks)} />
        </Field>
      )}
      <Field id="acceptance_date" label="Дата на приемане" error={errors.acceptance_date}>
        <input id="acceptance_date" type="date" value={date} max={localToday()} onChange={(e) => setDate(e.target.value)}
          className={inputClass(errors.acceptance_date)} />
      </Field>
      <FormError message={failure} />
      <button type="submit" disabled={finalize.isPending || !date || (needsRemarks && !remarks.trim())}
        className="rounded-md bg-success px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60">
        {finalize.isPending ? "Записване…" : "Финализирай приемането"}
      </button>
    </form>
  );
}

/** Today as "YYYY-MM-DD" in the browser's time zone (the backend rejects future dates). */
function localToday(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
}
