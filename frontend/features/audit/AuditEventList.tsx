"use client";

import Link from "next/link";
import { Fragment, useState } from "react";

import { Loading } from "@/components/feedback/Loading";
import { api } from "@/lib/api-client/client";
import type { components } from "@/lib/api-client/schema";
import { useHasPermission } from "@/lib/auth/permissions";

import { AUDIT_ACTION_LABELS, RESOURCE_TYPE_LABELS, actionLabel, formatDateTime, resourceHref } from "./labels";

type AuditEvent = components["schemas"]["AuditEventListItem"];

const PAGE_SIZE = 50;

/** The audit trail, read-only (spec 12 §11.3): who did what to which record, and when. */
export function AuditEventList() {
  const canRead = useHasPermission("AUDIT_READ");
  const [action, setAction] = useState("");
  const [resourceType, setResourceType] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState<string | null>(null);
  const { data, error, isPending } = api.useQuery("get", "/api/v1/audit-events", {
    params: { query: { action: action || undefined, resource_type: resourceType || undefined,
      date_from: dateFrom || undefined, date_to: dateTo || undefined, page, page_size: PAGE_SIZE } },
  }, { enabled: canRead });

  if (!canRead) return <p className="text-muted">Нямате достъп до одита.</p>;

  const filtered = Boolean(action || resourceType || dateFrom || dateTo);
  const reset = <T,>(set: (value: T) => void) => (value: T) => { set(value); setPage(1); };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3 text-sm">
        <Filter id="audit-action" label="Действие">
          <select id="audit-action" value={action} onChange={(e) => reset(setAction)(e.target.value)}
            className="rounded-md border border-border bg-surface px-3 py-1.5">
            <option value="">Всички</option>
            {Object.entries(AUDIT_ACTION_LABELS).map(([code, label]) => <option key={code} value={code}>{label}</option>)}
          </select>
        </Filter>
        <Filter id="audit-resource" label="Запис">
          <select id="audit-resource" value={resourceType} onChange={(e) => reset(setResourceType)(e.target.value)}
            className="rounded-md border border-border bg-surface px-3 py-1.5">
            <option value="">Всички</option>
            {Object.entries(RESOURCE_TYPE_LABELS).map(([code, label]) => <option key={code} value={code}>{label}</option>)}
          </select>
        </Filter>
        <Filter id="audit-from" label="От дата">
          <input id="audit-from" type="date" value={dateFrom} onChange={(e) => reset(setDateFrom)(e.target.value)}
            className="rounded-md border border-border bg-surface px-3 py-1.5" />
        </Filter>
        <Filter id="audit-to" label="До дата">
          <input id="audit-to" type="date" value={dateTo} onChange={(e) => reset(setDateTo)(e.target.value)}
            className="rounded-md border border-border bg-surface px-3 py-1.5" />
        </Filter>
      </div>

      <div className="overflow-x-auto rounded-lg border border-border bg-surface">
        <table className="w-full text-sm">
          <thead className="border-b border-border bg-canvas text-left text-xs uppercase tracking-wide text-muted">
            <tr>
              <th scope="col" className="px-3 py-2">Кога</th>
              <th scope="col" className="px-3 py-2">Потребител</th>
              <th scope="col" className="px-3 py-2">Действие</th>
              <th scope="col" className="px-3 py-2">Запис</th>
              <th scope="col" className="px-3 py-2"><span className="sr-only">Подробности</span></th>
            </tr>
          </thead>
          <tbody className="animate-fade-in">
            {data?.items.map((event) => (
              <Fragment key={event.id}>
                <tr className="border-b border-border last:border-0">
                  <td className="whitespace-nowrap px-3 py-2 tabular-nums">{formatDateTime(event.occurred_at)}</td>
                  <td className="px-3 py-2">{event.actor_name ?? (event.actor_type === "SYSTEM_JOB" ? "Система" : "—")}</td>
                  <td className="px-3 py-2">
                    {actionLabel(event.action)} <span className="font-mono text-xs text-muted">{event.action}</span>
                  </td>
                  <td className="px-3 py-2"><ResourceLink event={event} /></td>
                  <td className="px-3 py-2 text-right">
                    <button type="button" aria-expanded={open === event.id}
                      onClick={() => setOpen(open === event.id ? null : event.id)}
                      className="text-primary hover:underline">{open === event.id ? "Скрий" : "Подробности"}</button>
                  </td>
                </tr>
                {open === event.id && (
                  <tr className="border-b border-border bg-canvas">
                    <td colSpan={5} className="px-3 py-3"><EventDetails event={event} /></td>
                  </tr>
                )}
              </Fragment>
            ))}
          </tbody>
        </table>
        {isPending && <Loading className="p-4" />}
        {error && <p className="p-4 text-danger" role="alert">Одитът не можа да се зареди.</p>}
        {data && data.items.length === 0 && (
          <p className="p-4 text-muted">{filtered ? "Няма събития, отговарящи на филтъра." : "Все още няма събития."}</p>
        )}
      </div>

      {data && data.total > PAGE_SIZE && (
        <nav aria-label="Страници" className="flex items-center justify-end gap-3 text-sm">
          <span className="text-muted">Страница {data.page} · {data.total} събития</span>
          <button type="button" disabled={page === 1} onClick={() => setPage(page - 1)}
            className="rounded-md border border-border bg-surface px-3 py-1 disabled:opacity-50">Назад</button>
          <button type="button" disabled={!data.has_next} onClick={() => setPage(page + 1)}
            className="rounded-md border border-border bg-surface px-3 py-1 disabled:opacity-50">Напред</button>
        </nav>
      )}
    </div>
  );
}

function Filter({ id, label, children }: { id: string; label: string; children: React.ReactNode }) {
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-xs font-medium text-muted">{label}</label>
      {children}
    </div>
  );
}

export function ResourceLink({ event }: { event: Pick<AuditEvent, "resource_type" | "resource_id"> }) {
  const label = RESOURCE_TYPE_LABELS[event.resource_type] ?? event.resource_type;
  const href = resourceHref(event.resource_type, event.resource_id);
  return href ? <Link href={href} className="text-primary hover:underline">{label}</Link> : <span>{label}</span>;
}

function EventDetails({ event }: { event: AuditEvent }) {
  const parts: [string, unknown][] = [
    ["Преди", event.before_json], ["След", event.after_json], ["Допълнително", event.metadata_json],
  ];
  const shown = parts.filter(([, value]) => value && Object.keys(value as object).length > 0);
  return (
    <div className="space-y-2 text-xs">
      <p className="text-muted">ID на записа: <span className="font-mono">{event.resource_id}</span>
        {event.request_id && <> · заявка <span className="font-mono">{event.request_id}</span></>}</p>
      {shown.length === 0 && <p className="text-muted">Няма допълнителни данни.</p>}
      <div className="grid gap-3 md:grid-cols-3">
        {shown.map(([title, value]) => (
          <div key={title}>
            <p className="mb-1 font-medium">{title}</p>
            <pre className="overflow-x-auto rounded border border-border bg-surface p-2">{JSON.stringify(value, null, 2)}</pre>
          </div>
        ))}
      </div>
    </div>
  );
}
