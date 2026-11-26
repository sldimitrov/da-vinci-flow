"use client";

import Link from "next/link";
import { useDeferredValue, useState } from "react";

import { ExportLink } from "@/components/downloads/ExportLink";
import { Loading } from "@/components/feedback/Loading";
import { api } from "@/lib/api-client/client";
import { useHasPermission } from "@/lib/auth/permissions";

import { TRAINER_STATUS_LABELS, type TrainerStatus } from "./status";
import { TrainerStatusBadge } from "./TrainerStatusBadge";

const PAGE_SIZE = 50;

export function TrainerList() {
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<TrainerStatus | "">("");
  const [page, setPage] = useState(1);
  const deferredSearch = useDeferredValue(search.trim());
  const canCreate = useHasPermission("TRAINER_WRITE");
  const { data, error, isPending } = api.useQuery("get", "/api/v1/trainers", {
    params: { query: { q: deferredSearch || undefined, status: status || undefined, page, page_size: PAGE_SIZE } },
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end gap-3">
        <div className="space-y-1">
          <label htmlFor="trainer-search" className="block text-xs font-medium text-muted">Търсене</label>
          <input id="trainer-search" type="search" value={search} placeholder="Име, код или имейл"
            onChange={(e) => { setSearch(e.target.value); setPage(1); }}
            className="w-72 rounded-md border border-border bg-surface px-3 py-1.5" />
        </div>
        <div className="space-y-1">
          <label htmlFor="trainer-status" className="block text-xs font-medium text-muted">Статус</label>
          <select id="trainer-status" value={status} onChange={(e) => { setStatus(e.target.value as TrainerStatus | ""); setPage(1); }}
            className="rounded-md border border-border bg-surface px-3 py-1.5">
            <option value="">Всички</option>
            {Object.entries(TRAINER_STATUS_LABELS).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select>
        </div>
        <div className="ml-auto flex items-center gap-3">
          <ExportLink path="/api/v1/trainers/export" filters={{ q: deferredSearch, status }} />
          {canCreate && (
            <Link href="/trainers/new" className="rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover">
              Нов обучител
            </Link>
          )}
        </div>
      </div>

      <div className="overflow-x-auto rounded-lg border border-border bg-surface">
        <table className="w-full text-sm">
          <thead className="border-b border-border bg-canvas text-left text-xs uppercase tracking-wide text-muted">
            <tr>
              <th scope="col" className="px-3 py-2">Код</th>
              <th scope="col" className="px-3 py-2">Име</th>
              <th scope="col" className="px-3 py-2">Имейл</th>
              <th scope="col" className="px-3 py-2">Телефон</th>
              <th scope="col" className="px-3 py-2">Статус</th>
            </tr>
          </thead>
          <tbody className="animate-fade-in">
            {data?.items.map((t) => (
              <tr key={t.id} className="border-b border-border last:border-0 hover:bg-canvas">
                <td className="whitespace-nowrap px-3 py-2 font-mono text-xs">
                  <Link href={`/trainers/${t.id}`} className="text-primary hover:underline">{t.code}</Link>
                </td>
                <td className="px-3 py-2"><Link href={`/trainers/${t.id}`} className="hover:underline">{t.full_name}</Link></td>
                <td className="px-3 py-2">{t.email ?? "—"}</td>
                <td className="px-3 py-2">{t.phone ?? "—"}</td>
                <td className="px-3 py-2"><TrainerStatusBadge status={t.status} /></td>
              </tr>
            ))}
          </tbody>
        </table>
        {isPending && <Loading className="p-4" />}
        {error && <p className="p-4 text-danger" role="alert">Обучителите не можаха да се заредят.</p>}
        {data && data.items.length === 0 && (
          <p className="p-4 text-muted">{search || status ? "Няма обучители, отговарящи на филтъра." : "Все още няма обучители."}</p>
        )}
      </div>

      {data && data.total > PAGE_SIZE && (
        <nav aria-label="Страници" className="flex items-center justify-end gap-3 text-sm">
          <span className="text-muted">Страница {data.page} · {data.total} обучители</span>
          <button type="button" disabled={page === 1} onClick={() => setPage(page - 1)}
            className="rounded-md border border-border bg-surface px-3 py-1 disabled:opacity-50">Назад</button>
          <button type="button" disabled={!data.has_next} onClick={() => setPage(page + 1)}
            className="rounded-md border border-border bg-surface px-3 py-1 disabled:opacity-50">Напред</button>
        </nav>
      )}
    </div>
  );
}
