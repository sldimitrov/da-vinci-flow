"use client";

import Link from "next/link";

import { Loading } from "@/components/feedback/Loading";
import { api } from "@/lib/api-client/client";
import { formatDate, formatMoney } from "@/lib/formatting";

import { AssignmentStatusBadge } from "./AssignmentStatusBadge";
import type { AssignmentStatus } from "./status";

/** Assignments of one trainer, one course, or all of them (with an optional status filter). */
export function AssignmentTable({ trainerId, courseId, status }: {
  trainerId?: string; courseId?: string; status?: AssignmentStatus;
}) {
  const { data, error, isPending } = api.useQuery("get", "/api/v1/trainer-assignments", {
    params: { query: { trainer_id: trainerId, course_id: courseId, status, page_size: 200 } },
  });
  const showTrainer = !trainerId;
  const showCourse = !courseId;

  return (
    <div className="overflow-x-auto rounded-lg border border-border bg-surface">
      <table className="w-full text-sm">
        <thead className="border-b border-border bg-canvas text-left text-xs uppercase tracking-wide text-muted">
          <tr>
            <th scope="col" className="px-3 py-2">Код</th>
            {showTrainer && <th scope="col" className="px-3 py-2">Обучител</th>}
            {showCourse && <th scope="col" className="px-3 py-2">Курс</th>}
            <th scope="col" className="px-3 py-2">Период</th>
            <th scope="col" className="px-3 py-2 text-right">Хонорар (бруто)</th>
            <th scope="col" className="px-3 py-2">Статус</th>
          </tr>
        </thead>
        <tbody className="animate-fade-in">
          {data?.items.map((a) => (
            <tr key={a.id} className="border-b border-border last:border-0 hover:bg-canvas">
              <td className="whitespace-nowrap px-3 py-2 font-mono text-xs">
                <Link href={`/trainer-assignments/${a.id}`} className="text-primary hover:underline">{a.code}</Link>
              </td>
              {showTrainer && <td className="px-3 py-2">{a.trainer.full_name}</td>}
              {showCourse && <td className="px-3 py-2">{a.course.code} {a.course.name}</td>}
              <td className="whitespace-nowrap px-3 py-2">{formatDate(a.service_start_date)} – {formatDate(a.service_end_date)}</td>
              <td className="px-3 py-2 text-right tabular-nums">
                {a.gross_fee ? formatMoney(a.gross_fee, a.fee_currency ?? "") : "—"}
              </td>
              <td className="px-3 py-2"><AssignmentStatusBadge status={a.status} /></td>
            </tr>
          ))}
        </tbody>
      </table>
      {isPending && <Loading className="p-4" />}
      {error && <p className="p-4 text-danger" role="alert">Възлаганията не можаха да се заредят.</p>}
      {data && data.items.length === 0 && <p className="p-4 text-muted">Няма възлагания.</p>}
    </div>
  );
}
