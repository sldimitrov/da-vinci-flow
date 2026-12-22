"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useDeferredValue, useState } from "react";

import { Loading } from "@/components/feedback/Loading";
import { api } from "@/lib/api-client/client";
import { useHasPermission } from "@/lib/auth/permissions";
import { formatDate, formatMoney } from "@/lib/formatting";

import { CourseStatusBadge } from "./CourseStatusBadge";
import { STATUS_LABELS, type CourseStatus } from "./status";

const PAGE_SIZE = 50;

/** ?status= sets the starting filter (e.g. from a dashboard card). */
export function CourseList() {
  const [status, setStatus] = useState<CourseStatus | "">((useSearchParams().get("status") as CourseStatus) ?? "");
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);
  // Typing doesn't fire a request per keystroke while the previous one is running.
  const deferredSearch = useDeferredValue(search.trim());
  const canCreate = useHasPermission("COURSE_WRITE");

  const { data, error, isPending } = api.useQuery("get", "/api/v1/courses", {
    params: {
      query: {
        status: status || undefined,
        search: deferredSearch || undefined,
        page,
        page_size: PAGE_SIZE,
      },
    },
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <div className="space-y-1">
          <label htmlFor="course-search" className="block text-xs font-medium text-muted">Търсене</label>
          <input
            id="course-search"
            type="search"
            value={search}
            onChange={(e) => { setSearch(e.target.value); setPage(1); }}
            placeholder="Код или наименование"
            className="w-64 rounded-md border border-border bg-surface px-3 py-1.5"
          />
        </div>
        <div className="space-y-1">
          <label htmlFor="course-status" className="block text-xs font-medium text-muted">Статус</label>
          <select
            id="course-status"
            value={status}
            onChange={(e) => { setStatus(e.target.value as CourseStatus | ""); setPage(1); }}
            className="rounded-md border border-border bg-surface px-3 py-1.5"
          >
            <option value="">Всички</option>
            {Object.entries(STATUS_LABELS).map(([value, label]) => (
              <option key={value} value={value}>{label}</option>
            ))}
          </select>
        </div>
        {canCreate && (
          <Link
            href="/courses/new"
            className="ml-auto rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover"
          >
            Нов курс
          </Link>
        )}
      </div>

      <div className="overflow-x-auto rounded-lg border border-border bg-surface">
        <table className="w-full text-sm">
          <thead className="border-b border-border bg-canvas text-left text-xs uppercase tracking-wide text-muted">
            <tr>
              <th scope="col" className="px-3 py-2">Код</th>
              <th scope="col" className="px-3 py-2">ID на курса</th>
              <th scope="col" className="px-3 py-2">Наименование</th>
              <th scope="col" className="px-3 py-2">Начало</th>
              <th scope="col" className="px-3 py-2">Край</th>
              <th scope="col" className="px-3 py-2 text-right">Цена</th>
              <th scope="col" className="px-3 py-2">Статус</th>
            </tr>
          </thead>
          <tbody className="animate-fade-in">
            {data?.items.map((course) => (
              <tr key={course.id} className="border-b border-border last:border-0 hover:bg-canvas">
                <td className="whitespace-nowrap px-3 py-2 font-mono text-xs">
                  <Link href={`/courses/${course.id}`} className="text-primary hover:underline">{course.code}</Link>
                </td>
                <td className="whitespace-nowrap px-3 py-2 font-mono text-xs">{course.catalog_code ?? "—"}</td>
                <td className="px-3 py-2">
                  <Link href={`/courses/${course.id}`} className="hover:underline">{course.name}</Link>
                </td>
                <td className="px-3 py-2">{formatDate(course.start_date)}</td>
                <td className="px-3 py-2">{formatDate(course.end_date)}</td>
                <td className="px-3 py-2 text-right tabular-nums">{formatMoney(course.standard_price, course.currency)}</td>
                <td className="px-3 py-2"><CourseStatusBadge status={course.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
        {isPending && <Loading className="p-4" />}
        {error && <p className="p-4 text-danger" role="alert">Курсовете не можаха да се заредят.</p>}
        {data && data.items.length === 0 && (
          <p className="p-4 text-muted">
            {search || status ? "Няма курсове, отговарящи на филтрите." : "Все още няма курсове."}
          </p>
        )}
      </div>

      {data && data.total > PAGE_SIZE && (
        <nav aria-label="Страници" className="flex items-center justify-end gap-3 text-sm">
          <span className="text-muted">Страница {data.page} · {data.total} курса</span>
          <button type="button" disabled={page === 1} onClick={() => setPage(page - 1)}
            className="rounded-md border border-border bg-surface px-3 py-1 disabled:opacity-50">Назад</button>
          <button type="button" disabled={!data.has_next} onClick={() => setPage(page + 1)}
            className="rounded-md border border-border bg-surface px-3 py-1 disabled:opacity-50">Напред</button>
        </nav>
      )}
    </div>
  );
}
