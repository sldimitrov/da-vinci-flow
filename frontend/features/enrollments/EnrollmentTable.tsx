"use client";

import Link from "next/link";

import { api } from "@/lib/api-client/client";
import { formatMoney } from "@/lib/formatting";

import { EnrollmentStatusBadge } from "./EnrollmentStatusBadge";

/** Enrollments of one course or one participant (used on both detail pages). */
export function EnrollmentTable({ courseId, participantId }: { courseId?: string; participantId?: string }) {
  const { data, error, isPending } = api.useQuery("get", "/api/v1/enrollments", {
    params: { query: { course_id: courseId, participant_id: participantId, page_size: 200 } },
  });
  const showCourse = !courseId;

  return (
    <div className="overflow-x-auto rounded-lg border border-border bg-surface">
      <table className="w-full text-sm">
        <thead className="border-b border-border bg-canvas text-left text-xs uppercase tracking-wide text-muted">
          <tr>
            <th scope="col" className="px-3 py-2">Код</th>
            <th scope="col" className="px-3 py-2">{showCourse ? "Курс" : "Курсист"}</th>
            <th scope="col" className="px-3 py-2">Плаща</th>
            <th scope="col" className="px-3 py-2 text-right">Договорена цена</th>
            <th scope="col" className="px-3 py-2 text-right">Платено</th>
            <th scope="col" className="px-3 py-2 text-right">Остава</th>
            <th scope="col" className="px-3 py-2">Статус</th>
          </tr>
        </thead>
        <tbody>
          {data?.items.map((e) => (
            <tr key={e.id} className="border-b border-border last:border-0 hover:bg-canvas">
              <td className="px-3 py-2 font-mono text-xs">
                <Link href={`/enrollments/${e.id}`} className="text-primary hover:underline">{e.code}</Link>
              </td>
              <td className="px-3 py-2">{showCourse ? `${e.course.code} ${e.course.name}` : e.participant.full_name}</td>
              <td className="px-3 py-2">{e.payer?.display_name ?? "Курсистът"}</td>
              <td className="px-3 py-2 text-right tabular-nums">{formatMoney(e.agreed_price, e.currency)}</td>
              <td className="px-3 py-2 text-right tabular-nums">{e.status === "DRAFT" ? "—" : formatMoney(e.paid, e.currency)}</td>
              <td className="px-3 py-2 text-right tabular-nums">
                {e.status === "DRAFT" ? "—" : formatMoney(e.outstanding, e.currency)}
                {Number(e.overdue) > 0 && (
                  <span className="ml-2 rounded border border-danger/30 bg-danger/5 px-1.5 py-0.5 text-xs font-semibold text-danger"
                    title={`Просрочено: ${formatMoney(e.overdue, e.currency)}`}>Просрочено</span>
                )}
              </td>
              <td className="px-3 py-2"><EnrollmentStatusBadge status={e.status} /></td>
            </tr>
          ))}
        </tbody>
      </table>
      {isPending && <p className="p-4 text-muted" role="status">Зареждане…</p>}
      {error && <p className="p-4 text-danger" role="alert">Записванията не можаха да се заредят.</p>}
      {data && data.items.length === 0 && <p className="p-4 text-muted">Няма записвания.</p>}
    </div>
  );
}
