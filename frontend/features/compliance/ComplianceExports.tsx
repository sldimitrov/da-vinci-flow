"use client";

import { FileSpreadsheet } from "lucide-react";
import { useState } from "react";

import { useHasPermission } from "@/lib/auth/permissions";

const REPORTS = [
  {
    type: "D1",
    title: "Декларация обр. 1 (D1)",
    description:
      "Официалният образец 1, попълнен за всеки хонорар — за последния месец на работата: ЕГН, фамилия, осигурителен доход и вноските за сметка на лицето и на възложителя.",
  },
  {
    type: "D6",
    title: "Декларация обр. 6 (D6)",
    description: "Официалният образец 6 с данните на фирмата и вноските по фондове, събрани за месеца.",
  },
] as const;

function currentMonth(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

/**
 * D1 / D6 for a month as Excel (UC-B9). The backend selects the approved calculations, builds the rows
 * and audits the download; this screen only picks the month and offers the files.
 */
export function ComplianceExports() {
  const canExport = useHasPermission("COMPLIANCE_READ");
  const [month, setMonth] = useState(currentMonth);

  if (!canExport) {
    return <p className="text-muted">Нямате достъп до отчетността.</p>;
  }

  return (
    <div className="max-w-3xl space-y-4">
      <p className="text-sm text-muted">
        Данните за D1 и D6 от одобрените изчисления на хонорари, за да ги подадете към НАП с вашия софтуер.
        Хонорарът е в месеца на <strong>планираната дата на плащане</strong>. Кодовете на НАП (корекция, вид
        осигурен, вид плащане), дните и часовете остават за попълване. Листът „Данни“ показва откъде идва всяка
        сума. D1 съдържа пълния ЕГН / ЛНЧ; всяко изтегляне се записва в одита.
      </p>

      <label className="flex items-center gap-3 text-sm">
        <span className="font-medium">Месец</span>
        <input type="month" value={month} onChange={(e) => setMonth(e.target.value)} required
          className="rounded-md border border-border bg-surface px-3 py-1.5" />
      </label>

      <div className="grid gap-3 sm:grid-cols-2">
        {REPORTS.map((report) => (
          <div key={report.type} className="flex flex-col gap-3 rounded-lg border border-border bg-surface p-4">
            <h2 className="font-semibold">{report.title}</h2>
            <p className="flex-1 text-sm text-muted">{report.description}</p>
            {month ? (
              <a href={`/api/v1/compliance/export?${new URLSearchParams({ report_type: report.type, month })}`}
                download
                className="inline-flex items-center gap-2 self-start rounded-md border border-primary px-3 py-1.5 text-sm font-medium text-primary hover:bg-primary-soft">
                <FileSpreadsheet aria-hidden="true" className="size-4" />
                Изтегли {report.type} (Excel)
              </a>
            ) : (
              <span className="text-sm text-muted">Изберете месец.</span>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}
