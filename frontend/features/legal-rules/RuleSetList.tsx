"use client";

import Link from "next/link";

import { Loading } from "@/components/feedback/Loading";
import { api } from "@/lib/api-client/client";
import { formatDate } from "@/lib/formatting";

import { RULE_SET_STATUS_LABELS, RULE_SET_STATUS_TONES } from "./status";

/** Versioned legal values (ADR-0003): one row per version, newest period first. */
export function RuleSetList() {
  const { data, error, isPending } = api.useQuery("get", "/api/v1/legal-rule-sets");
  if (isPending) return <Loading page />;
  if (error || !data) return <p className="text-danger" role="alert">Правните правила не можаха да се заредят.</p>;

  return (
    <div className="space-y-3">
      <p className="max-w-3xl text-sm text-muted">
        Ставките и праговете, по които се изчислява нетният хонорар. Активна версия не се променя — промяната е нова
        версия, която счетоводителят активира. Вече одобрените хонорари пазят правилата, с които са изчислени.
      </p>
      <div className="overflow-x-auto rounded-lg border border-border bg-surface">
        <table className="w-full text-sm">
          <thead className="bg-canvas text-left text-xs text-muted">
            <tr>
              <th scope="col" className="px-3 py-2">Код</th>
              <th scope="col" className="px-3 py-2">Версия</th>
              <th scope="col" className="px-3 py-2">Период</th>
              <th scope="col" className="px-3 py-2">Статус</th>
              <th scope="col" className="px-3 py-2">Активирана на</th>
            </tr>
          </thead>
          <tbody>
            {data.map((r) => (
              <tr key={r.id} className="border-t border-border hover:bg-canvas">
                <td className="px-3 py-2">
                  <Link href={`/legal-rules/${r.id}`} className="font-mono text-primary hover:underline">{r.code}</Link>
                </td>
                <td className="px-3 py-2 tabular-nums">{r.version_no}</td>
                <td className="px-3 py-2">{formatDate(r.valid_from)} – {r.valid_to ? formatDate(r.valid_to) : "без край"}</td>
                <td className="px-3 py-2">
                  <span className={`rounded border px-2 py-0.5 text-xs ${RULE_SET_STATUS_TONES[r.status]}`}>
                    {RULE_SET_STATUS_LABELS[r.status]}
                  </span>
                </td>
                <td className="px-3 py-2">{r.activated_at ? formatDate(r.activated_at) : "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
