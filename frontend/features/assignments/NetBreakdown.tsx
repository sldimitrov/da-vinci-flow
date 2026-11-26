"use client";

import { useState } from "react";

import type { components } from "@/lib/api-client/schema";
import { formatDate, formatMoney, formatPercent } from "@/lib/formatting";

type Breakdown = components["schemas"]["NetFeeBreakdown"];
type Row = components["schemas"]["NetFeeRow"];

/**
 * "Where each euro goes" (2026-11-03): net and company cost on top, then every step from gross to net
 * and the company's contributions. Every label, rate, amount and reason comes from the backend; this
 * component only lays them out (no arithmetic here).
 */
export function NetBreakdown({ breakdown, currency }: { breakdown: Breakdown; currency: string }) {
  const [byMonth, setByMonth] = useState(false);
  const amount = (key: string) => breakdown.totals.find((r) => r.key === key)?.amount;

  return (
    <div className="space-y-4">
      <div className="grid gap-3 sm:grid-cols-2">
        <Tile label="Нето за получаване" value={formatMoney(amount("net_amount"), currency)} tone="text-success" />
        <Tile label="Общ разход за възложителя" value={formatMoney(amount("employer_total_cost"), currency)}
          tone="text-text" />
      </div>

      <Rows rows={breakdown.totals} currency={currency} />

      {breakdown.months.length > 1 && (
        <div>
          <button type="button" onClick={() => setByMonth(!byMonth)} aria-expanded={byMonth}
            className="text-sm text-primary underline">
            {byMonth ? "Скрий разбивката по месеци" : `По месеци (${breakdown.months.length})`}
          </button>
          {byMonth && (
            <div className="mt-3 grid gap-4 lg:grid-cols-2">
              {breakdown.months.map((m) => (
                <div key={m.month} className="rounded-md border border-border p-3">
                  <h4 className="mb-2 text-sm font-medium">{formatDate(m.month).slice(3)}</h4>
                  <Rows rows={m.rows} currency={currency} />
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function Tile({ label, value, tone }: { label: string; value: string; tone: string }) {
  return (
    <div className="rounded-lg border border-border bg-canvas px-4 py-3">
      <div className="text-xs text-muted">{label}</div>
      <div className={`text-2xl font-semibold tabular-nums ${tone}`}>{value}</div>
    </div>
  );
}

const ROW_STYLES: Record<Row["kind"], string> = {
  amount: "",
  deduction: "",
  subtotal: "text-muted",
  total: "border-t border-border font-semibold",
  payer: "text-muted",
};

function Rows({ rows, currency }: { rows: Row[]; currency: string }) {
  return (
    <table className="w-full text-sm">
      <tbody>
        {rows.map((row) => (
          <tr key={row.key} className={ROW_STYLES[row.kind]}>
            <td className="py-1.5 pr-4 align-top">
              {row.label}
              {row.rate_percent && <span className="text-muted"> ({formatPercent(row.rate_percent)})</span>}
              {row.note && <div className="text-xs font-normal text-muted">{row.note}</div>}
            </td>
            <td className="whitespace-nowrap py-1.5 text-right align-top tabular-nums">
              {row.kind === "deduction" && row.amount !== "0.00" ? "−" : ""}
              {formatMoney(row.amount, currency)}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
