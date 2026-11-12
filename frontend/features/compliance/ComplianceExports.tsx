"use client";

import { FileSpreadsheet } from "lucide-react";
import { useState } from "react";

import { Loading } from "@/components/feedback/Loading";
import { api } from "@/lib/api-client/client";
import { useHasPermission } from "@/lib/auth/permissions";
import { formatDate } from "@/lib/formatting";

const REPORTS = [
  {
    type: "D1",
    title: "Декларация обр. 1 (D1) — по обучител",
    description:
      "Един файл за всички обучители от таблицата: отделен лист-образец за всеки обучител и месец на услугата. " +
      "ЕГН, фамилия, осигурителен доход и вноските за сметка на лицето и на възложителя.",
  },
  {
    type: "D6",
    title: "Декларация обр. 6 (D6) — за фирмата",
    description:
      "Един образец за цялата фирма: вноските по фондове, събрани от всички обучители в таблицата.",
  },
] as const;

function currentMonth(): string {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, "0")}`;
}

/** "2027-03-01" → "03.2027" */
function formatMonth(isoDate: string): string {
  const [year, month] = isoDate.split("-");
  return `${month}.${year}`;
}

/**
 * D1 / D6 for a month as Excel (UC-B9). The backend selects the approved calculations, builds the rows
 * and audits the download; this screen only picks the month, shows who is included and offers the files.
 */
export function ComplianceExports() {
  const canExport = useHasPermission("COMPLIANCE_READ");
  const [month, setMonth] = useState(currentMonth);

  if (!canExport) {
    return <p className="text-muted">Нямате достъп до отчетността.</p>;
  }

  return (
    <div className="max-w-4xl space-y-4">
      <p className="text-sm text-muted">
        D1 и D6 от одобрените изчисления на хонорари, за да ги подадете към НАП с вашия софтуер. Не избирате
        обучител: файлът съдържа <strong>всички хонорари с планирана дата на плащане в избрания месец</strong>.
        Кодовете на НАП (корекция, вид осигурен, вид плащане), дните и часовете остават за попълване. Листът
        „Данни“ показва откъде идва всяка сума. D1 съдържа пълния ЕГН / ЛНЧ; всяко изтегляне се записва в одита.
      </p>

      <label className="flex items-center gap-3 text-sm">
        <span className="font-medium">Месец на плащане</span>
        <input type="month" value={month} onChange={(e) => setMonth(e.target.value)} required
          className="rounded-md border border-border bg-surface px-3 py-1.5" />
      </label>

      {month ? <MonthPreview month={month} /> : <p className="text-sm text-muted">Изберете месец.</p>}
    </div>
  );
}

function MonthPreview({ month }: { month: string }) {
  const { data, error, isPending } = api.useQuery("get", "/api/v1/compliance/export/preview", {
    params: { query: { month } },
  });

  if (isPending) return <Loading />;
  if (error || !data) {
    return <p className="text-danger" role="alert">Данните за месеца не можаха да се заредят.</p>;
  }

  const counts = { D1: `${data.d1_form_count} ${data.d1_form_count === 1 ? "лист" : "листа"}`,
    D6: `${data.d6_column_count} ${data.d6_column_count === 1 ? "месец" : "месеца"} на услугата` };

  return (
    <div className="space-y-4">
      {data.rows.length === 0 ? (
        <p className="rounded-lg border border-border bg-surface p-4 text-sm text-muted">
          Няма одобрени хонорари с планирано плащане през {formatMonth(`${month}-01`)}. Файловете ще бъдат празни
          образци.
        </p>
      ) : (
      <div className="overflow-x-auto rounded-lg border border-border bg-surface">
        <table className="w-full text-sm">
          <caption className="px-3 py-2 text-left text-sm font-medium">
            Включени във файловете ({data.rows.length})
          </caption>
          <thead className="border-b border-border bg-canvas text-left text-xs uppercase tracking-wide text-muted">
            <tr>
              <th scope="col" className="px-3 py-2">Обучител</th>
              <th scope="col" className="px-3 py-2">Възлагане</th>
              <th scope="col" className="px-3 py-2">Курс</th>
              <th scope="col" className="px-3 py-2">Месец на услугата (D1)</th>
              <th scope="col" className="px-3 py-2">Планирано плащане</th>
              <th scope="col" className="px-3 py-2">Договор подписан</th>
            </tr>
          </thead>
          <tbody className="animate-fade-in">
            {data.rows.map((row) => (
              <tr key={`${row.assignment_code}-${row.calculation_version}`}
                className="border-b border-border last:border-0">
                <td className="px-3 py-2">{row.trainer_name}</td>
                <td className="whitespace-nowrap px-3 py-2 font-mono text-xs">{row.assignment_code}</td>
                <td className="px-3 py-2">{row.course_name}</td>
                <td className="px-3 py-2">{row.service_months.map(formatMonth).join(", ")}</td>
                <td className="whitespace-nowrap px-3 py-2">{formatDate(row.payment_date)}</td>
                <td className="px-3 py-2">
                  {row.contract_signed ? "Да" : <span className="text-warning">Не</span>}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      )}

      <div className="grid gap-3 sm:grid-cols-2">
        {REPORTS.map((report) => (
          <div key={report.type} className="flex flex-col gap-3 rounded-lg border border-border bg-surface p-4">
            <h2 className="font-semibold">{report.title}</h2>
            <p className="flex-1 text-sm text-muted">{report.description}</p>
            <a href={`/api/v1/compliance/export?${new URLSearchParams({ report_type: report.type, month })}`}
              download
              className="inline-flex items-center gap-2 self-start rounded-md border border-primary px-3 py-1.5 text-sm font-medium text-primary hover:bg-primary-soft">
              <FileSpreadsheet aria-hidden="true" className="size-4" />
              Изтегли {report.type} (Excel, {counts[report.type]})
            </a>
          </div>
        ))}
      </div>
    </div>
  );
}
