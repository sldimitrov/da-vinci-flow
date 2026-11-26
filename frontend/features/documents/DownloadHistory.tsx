"use client";

import { useState } from "react";

import { Loading } from "@/components/feedback/Loading";
import { ResourceLink } from "@/features/audit/AuditEventList";
import { DOCUMENT_TYPE_LABELS, formatDateTime } from "@/features/audit/labels";
import { api } from "@/lib/api-client/client";
import { useHasPermission } from "@/lib/auth/permissions";

const PAGE_SIZE = 50;
const DOWNLOAD_ACTIONS = "DOCUMENT_DOWNLOADED,EXPORT_DOWNLOADED";

/**
 * Who downloaded which document and when. Documents are filled in from the data on every download, not
 * stored (spec 12 UI-023, MVP), so the history comes from the audit trail.
 */
export function DownloadHistory() {
  const canRead = useHasPermission("AUDIT_READ");
  const [page, setPage] = useState(1);
  const { data, error, isPending } = api.useQuery("get", "/api/v1/audit-events", {
    params: { query: { action: DOWNLOAD_ACTIONS, page, page_size: PAGE_SIZE } },
  }, { enabled: canRead });

  if (!canRead) return <p className="text-muted">Нямате достъп до историята на документите.</p>;

  return (
    <div className="space-y-4">
      <p className="max-w-3xl text-sm text-muted">
        Документите се попълват от данните при всяко изтегляне и не се пазят като файлове. Тук е историята на
        изтеглянията; самият документ се тегли от записа (възлагане, обучител, отчетност).
      </p>
      <div className="overflow-x-auto rounded-lg border border-border bg-surface">
        <table className="w-full text-sm">
          <thead className="border-b border-border bg-canvas text-left text-xs uppercase tracking-wide text-muted">
            <tr>
              <th scope="col" className="px-3 py-2">Кога</th>
              <th scope="col" className="px-3 py-2">Потребител</th>
              <th scope="col" className="px-3 py-2">Документ</th>
              <th scope="col" className="px-3 py-2">Запис</th>
              <th scope="col" className="px-3 py-2">Шаблон / филтри</th>
            </tr>
          </thead>
          <tbody className="animate-fade-in">
            {data?.items.map((event) => {
              const meta = event.metadata_json as Record<string, unknown>;
              const type = String(meta.document_type ?? meta.export_type ?? "");
              const extra = meta.template ? String(meta.template)
                : Array.isArray(meta.filters) && meta.filters.length > 0 ? `филтри: ${meta.filters.join(", ")}` : "—";
              return (
                <tr key={event.id} className="border-b border-border last:border-0">
                  <td className="whitespace-nowrap px-3 py-2 tabular-nums">{formatDateTime(event.occurred_at)}</td>
                  <td className="px-3 py-2">{event.actor_name ?? "—"}</td>
                  <td className="px-3 py-2">{DOCUMENT_TYPE_LABELS[type] ?? type}
                    {typeof meta.row_count === "number" && <span className="text-muted"> · {meta.row_count} реда</span>}</td>
                  <td className="px-3 py-2">
                    {event.action === "EXPORT_DOWNLOADED" ? <span className="text-muted">Експорт</span> : <ResourceLink event={event} />}
                  </td>
                  <td className="px-3 py-2 font-mono text-xs text-muted">{extra}</td>
                </tr>
              );
            })}
          </tbody>
        </table>
        {isPending && <Loading className="p-4" />}
        {error && <p className="p-4 text-danger" role="alert">Историята не можа да се зареди.</p>}
        {data && data.items.length === 0 && <p className="p-4 text-muted">Все още няма изтеглени документи.</p>}
      </div>

      {data && data.total > PAGE_SIZE && (
        <nav aria-label="Страници" className="flex items-center justify-end gap-3 text-sm">
          <span className="text-muted">Страница {data.page} · {data.total} изтегляния</span>
          <button type="button" disabled={page === 1} onClick={() => setPage(page - 1)}
            className="rounded-md border border-border bg-surface px-3 py-1 disabled:opacity-50">Назад</button>
          <button type="button" disabled={!data.has_next} onClick={() => setPage(page + 1)}
            className="rounded-md border border-border bg-surface px-3 py-1 disabled:opacity-50">Напред</button>
        </nav>
      )}
    </div>
  );
}
