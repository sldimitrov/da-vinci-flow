"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useDeferredValue, useState } from "react";

import { api } from "@/lib/api-client/client";
import { useHasPermission } from "@/lib/auth/permissions";

import { EnrollmentRows } from "./EnrollmentTable";
import { ENROLLMENT_STATUS_LABELS, type EnrollmentStatus } from "./status";

const PAGE_SIZE = 50;

/** Payment filter: the backend derives these from each payment plan (never computed here). */
const PAYMENT_FILTERS = {
  "": { label: "Всички", query: {} },
  overdue: { label: "Само просрочени", query: { overdue: true } },
  UNPAID: { label: "Неплатени", query: { payment_status: "UNPAID" } },
  PARTIAL: { label: "Частично платени", query: { payment_status: "PARTIAL" } },
  PAID: { label: "Платени изцяло", query: { payment_status: "PAID" } },
} as const;
type PaymentFilter = keyof typeof PAYMENT_FILTERS;

/** All enrollments (spec 12 UI-A03). ?overdue=true / ?status= / ?course_id= set the starting filters. */
export function EnrollmentList() {
  const params = useSearchParams();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<EnrollmentStatus | "">((params.get("status") as EnrollmentStatus) ?? "");
  const [payment, setPayment] = useState<PaymentFilter>(params.get("overdue") === "true" ? "overdue" : "");
  const [courseId, setCourseId] = useState(params.get("course_id") ?? "");
  const [page, setPage] = useState(1);
  const deferredSearch = useDeferredValue(search.trim());
  const canCreate = useHasPermission("PARTICIPANT_WRITE");

  const courses = api.useQuery("get", "/api/v1/courses", { params: { query: { page_size: 200 } } });
  const { data, error, isPending } = api.useQuery("get", "/api/v1/enrollments", {
    params: {
      query: {
        q: deferredSearch || undefined, status: status || undefined, course_id: courseId || undefined,
        ...PAYMENT_FILTERS[payment].query, page, page_size: PAGE_SIZE,
      },
    },
  });
  const filtered = !!(search || status || payment || courseId);
  const reset = <T,>(setter: (value: T) => void) => (value: T) => { setter(value); setPage(1); };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <div className="space-y-1">
          <label htmlFor="enrollment-search" className="block text-xs font-medium text-muted">Търсене</label>
          <input id="enrollment-search" type="search" value={search} placeholder="Курсист, код или курс"
            onChange={(e) => reset(setSearch)(e.target.value)}
            className="w-64 rounded-md border border-border bg-surface px-3 py-1.5" />
        </div>
        <div className="space-y-1">
          <label htmlFor="enrollment-course" className="block text-xs font-medium text-muted">Курс</label>
          <select id="enrollment-course" value={courseId} onChange={(e) => reset(setCourseId)(e.target.value)}
            className="max-w-64 rounded-md border border-border bg-surface px-3 py-1.5">
            <option value="">Всички курсове</option>
            {courses.data?.items.map((c) => <option key={c.id} value={c.id}>{c.code} {c.name}</option>)}
          </select>
        </div>
        <div className="space-y-1">
          <label htmlFor="enrollment-status" className="block text-xs font-medium text-muted">Статус</label>
          <select id="enrollment-status" value={status} onChange={(e) => reset(setStatus)(e.target.value as EnrollmentStatus | "")}
            className="rounded-md border border-border bg-surface px-3 py-1.5">
            <option value="">Всички</option>
            {Object.entries(ENROLLMENT_STATUS_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </div>
        <div className="space-y-1">
          <label htmlFor="enrollment-payment" className="block text-xs font-medium text-muted">Плащания</label>
          <select id="enrollment-payment" value={payment} onChange={(e) => reset(setPayment)(e.target.value as PaymentFilter)}
            className="rounded-md border border-border bg-surface px-3 py-1.5">
            {Object.entries(PAYMENT_FILTERS).map(([value, f]) => <option key={value} value={value}>{f.label}</option>)}
          </select>
        </div>
        {/* Enrolling starts from a course; with a course chosen above, enroll straight into it. */}
        {canCreate && (
          // With a course filter the course is fixed; without it the form asks for one.
          <Link href={courseId ? `/enrollments/new?course_id=${courseId}` : "/enrollments/new"}
            className="ml-auto rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover">
            Ново записване
          </Link>
        )}
      </div>

      <EnrollmentRows items={data?.items} isPending={isPending} error={!!error}
        emptyText={filtered ? "Няма записвания, отговарящи на филтъра." : "Все още няма записвания."} />

      {data && data.total > PAGE_SIZE && (
        <nav aria-label="Страници" className="flex items-center justify-end gap-3 text-sm">
          <span className="text-muted">Страница {data.page} · {data.total} записвания</span>
          <button type="button" disabled={page === 1} onClick={() => setPage(page - 1)}
            className="rounded-md border border-border bg-surface px-3 py-1 disabled:opacity-50">Назад</button>
          <button type="button" disabled={!data.has_next} onClick={() => setPage(page + 1)}
            className="rounded-md border border-border bg-surface px-3 py-1 disabled:opacity-50">Напред</button>
        </nav>
      )}
    </div>
  );
}
