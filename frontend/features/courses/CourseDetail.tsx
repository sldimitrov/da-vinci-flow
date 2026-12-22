"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { Loading } from "@/components/feedback/Loading";
import { PageHeader } from "@/components/shell/PageHeader";
import { AssignmentTable } from "@/features/assignments/AssignmentTable";
import { EnrollmentTable } from "@/features/enrollments/EnrollmentTable";
import { api } from "@/lib/api-client/client";
import { apiError } from "@/lib/api-client/errors";
import { useHasPermission } from "@/lib/auth/permissions";
import { formatDate, formatMoney } from "@/lib/formatting";

import { CourseStatusBadge } from "./CourseStatusBadge";
import { ACTION_LABELS, type CourseAction } from "./status";

const ACTION_PATHS = {
  open: "/api/v1/courses/{course_id}/open",
  start: "/api/v1/courses/{course_id}/start",
  complete: "/api/v1/courses/{course_id}/complete",
  cancel: "/api/v1/courses/{course_id}/cancel",
  archive: "/api/v1/courses/{course_id}/archive",
} as const;

export function CourseDetail({ courseId }: { courseId: string }) {
  const queryClient = useQueryClient();
  const params = { params: { path: { course_id: courseId } } };
  const { data: course, error, isPending } = api.useQuery("get", "/api/v1/courses/{course_id}", params);
  const canEnroll = useHasPermission("PARTICIPANT_WRITE");
  const canAssign = useHasPermission("ASSIGNMENT_WRITE");

  const [cancelling, setCancelling] = useState(false);
  const [reason, setReason] = useState("");
  const [actionError, setActionError] = useState<string | null>(null);

  // One mutation per action, always created in the same order (rules of hooks).
  const mutations = {
    open: api.useMutation("post", ACTION_PATHS.open),
    start: api.useMutation("post", ACTION_PATHS.start),
    complete: api.useMutation("post", ACTION_PATHS.complete),
    cancel: api.useMutation("post", ACTION_PATHS.cancel),
    archive: api.useMutation("post", ACTION_PATHS.archive),
  };
  const running = (Object.keys(mutations) as CourseAction[]).find((a) => mutations[a].isPending) ?? null;

  function run(action: CourseAction) {
    setActionError(null);
    mutations[action].mutate(
      { params: { path: { course_id: courseId } }, body: action === "cancel" ? { reason } : {} },
      {
        onSuccess: (updated) => {
          // Show the updated course immediately and refresh the list in the background.
          queryClient.setQueryData(["get", "/api/v1/courses/{course_id}", params], updated);
          queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/courses"] });
          setCancelling(false);
          setReason("");
        },
        onError: (failure) => {
          setActionError(apiError(failure)?.message ?? "Действието не бе изпълнено.");
          // Someone else may have changed the course (409): reload it so the
          // page shows the real status and the actions that are still allowed.
          queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/courses/{course_id}", params] });
        },
      },
    );
  }

  if (isPending) return <Loading page />;
  if (error || !course) {
    const notFound = apiError(error)?.code === "NOT_FOUND";
    return <p className="text-danger" role="alert">{notFound ? "Курсът не е намерен." : "Курсът не можа да се зареди."}</p>;
  }

  const actions = course.allowed_actions as CourseAction[];
  const forwardActions = actions.filter((a) => a !== "cancel");

  return (
    <>
      <PageHeader
        title={course.name}
        breadcrumbs={["Курсове", course.code]}
        actions={
          <>
            {forwardActions.map((action, index) => (
              <button
                key={action}
                type="button"
                disabled={running !== null}
                onClick={() => run(action)}
                // One primary action per area (spec 12 §4.1).
                className={index === 0
                  ? "rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover disabled:opacity-60"
                  : "rounded-md border border-border bg-surface px-4 py-2 disabled:opacity-60"}
              >
                {running === action ? "…" : ACTION_LABELS[action]}
              </button>
            ))}
            {actions.includes("cancel") && !cancelling && (
              <button type="button" onClick={() => setCancelling(true)}
                className="ml-4 rounded-md border border-danger/40 px-4 py-2 text-danger hover:bg-danger/5">
                {ACTION_LABELS.cancel}
              </button>
            )}
          </>
        }
      />

      {cancelling && (
        <div className="mb-5 max-w-xl space-y-3 rounded-lg border border-danger/40 bg-danger/5 p-4">
          <label htmlFor="cancel-reason" className="block text-sm font-medium text-danger">
            Причина за отмяната (задължителна)
          </label>
          <textarea id="cancel-reason" rows={2} value={reason} onChange={(e) => setReason(e.target.value)}
            className="w-full rounded-md border border-border bg-surface px-3 py-2" />
          <div className="flex gap-3">
            <button type="button" disabled={!reason.trim() || running !== null} onClick={() => run("cancel")}
              className="rounded-md bg-danger px-4 py-2 font-medium text-white disabled:opacity-60">
              Потвърди отмяната
            </button>
            <button type="button" onClick={() => { setCancelling(false); setReason(""); }}
              className="rounded-md border border-border bg-surface px-4 py-2">
              Назад
            </button>
          </div>
        </div>
      )}

      {actionError && (
        <p role="alert" className="mb-5 rounded-md border border-danger/30 bg-danger/5 px-3 py-2 text-sm text-danger">{actionError}</p>
      )}

      <dl className="grid max-w-3xl grid-cols-[12rem_1fr] gap-x-6 gap-y-3 rounded-lg border border-border bg-surface p-6 text-sm">
        <dt className="text-muted">Код</dt>
        <dd className="font-mono">{course.code}</dd>
        <dt className="text-muted">ID на курса</dt>
        <dd className="font-mono">{course.catalog_code ?? "—"}</dd>
        <dt className="text-muted">Статус</dt>
        <dd><CourseStatusBadge status={course.status} /></dd>
        <dt className="text-muted">Период</dt>
        <dd>{formatDate(course.start_date)} – {formatDate(course.end_date)}</dd>
        <dt className="text-muted">Стандартна цена</dt>
        <dd className="tabular-nums">{formatMoney(course.standard_price, course.currency)}</dd>
        <dt className="text-muted">Бележки</dt>
        <dd className="whitespace-pre-wrap">{course.notes || "—"}</dd>
      </dl>

      <div className="mb-2 mt-8 flex max-w-5xl items-center justify-between">
        <h2 className="text-base font-semibold text-primary">Записани курсисти</h2>
        {canEnroll && (course.status === "OPEN" || course.status === "ACTIVE") && (
          <Link href={`/enrollments/new?course_id=${course.id}`}
            className="rounded-md border border-primary px-3 py-1.5 text-sm font-medium text-primary hover:bg-primary-soft">
            + Запиши курсист
          </Link>
        )}
      </div>
      <div className="max-w-5xl">
        <EnrollmentTable courseId={course.id} />
      </div>

      <div className="mb-2 mt-8 flex max-w-5xl items-center justify-between">
        <h2 className="text-base font-semibold text-primary">Обучители</h2>
        {canAssign && course.status !== "CANCELLED" && course.status !== "ARCHIVED" && (
          <Link href={`/trainer-assignments/new?course_id=${course.id}`}
            className="rounded-md border border-primary px-3 py-1.5 text-sm font-medium text-primary hover:bg-primary-soft">
            + Възложи обучител
          </Link>
        )}
      </div>
      <div className="max-w-5xl">
        <AssignmentTable courseId={course.id} />
      </div>
    </>
  );
}
