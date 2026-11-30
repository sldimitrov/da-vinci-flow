"use client";

import { useQueryClient } from "@tanstack/react-query";
import { FileSpreadsheet } from "lucide-react";
import { useState } from "react";

import { Loading } from "@/components/feedback/Loading";
import { FormError } from "@/components/forms/Field";
import { AssignmentStatusBadge } from "@/features/assignments/AssignmentStatusBadge";
import { api } from "@/lib/api-client/client";
import { apiError } from "@/lib/api-client/errors";
import { useHasPermission } from "@/lib/auth/permissions";
import { formatDate } from "@/lib/formatting";

const REPORTS = [
  {
    type: "D1",
    title: "Декларация обр. 1 (D1) — по обучител",
    description:
      "Един лист-образец за всеки осигурен обучител и месец на услугата (всичките му хонорари за месеца " +
      "заедно). ЕГН, фамилия, вид осигурен 14, осигурителен доход и вноските за сметка на лицето и на възложителя.",
  },
  {
    type: "D6",
    title: "Декларация обр. 6 (D6) — за фирмата",
    description:
      "Един образец за цялата фирма: вноските по фондове (лице + възложител), събрани по месец на услугата, " +
      "вид плащане 4, дата — последният ден на месеца на плащане.",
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
        обучител: файловете съдържат <strong>всички хонорари, платени в избрания месец, по които има
        осигуровки</strong>. Още неплатените са показани като прогноза и не влизат. Хонорар без осигуровки (под
        минималната заплата, самоосигуряващо се лице) няма D1 и не добавя нищо към D6.
        Кодът за корекция, дните и часовете остават за попълване. Листът „Данни“ показва откъде идва всяка
        сума. D1 съдържа пълния ЕГН / ЛНЧ; всяко изтегляне се записва в одита.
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
  const queryClient = useQueryClient();
  const canMark = useHasPermission("COMPLIANCE_WRITE");
  const [confirming, setConfirming] = useState(false);
  const [marked, setMarked] = useState<number | null>(null);
  const previewKey = { params: { query: { month } } };
  const { data, error, isPending } = api.useQuery("get", "/api/v1/compliance/export/preview", previewKey);
  const markReported = api.useMutation("post", "/api/v1/compliance/mark-reported");

  if (isPending) return <Loading />;
  if (error || !data) {
    return <p className="text-danger" role="alert">Данните за месеца не можаха да се заредят.</p>;
  }

  const paidCount = data.rows.filter((row) => row.assignment_status === "PAID").length;
  const unpaidCount = data.rows.filter((row) => row.assignment_status !== "PAID" && row.assignment_status !== "REPORTED").length;

  function markMonth() {
    markReported.mutate({ body: { month } }, {
      onSuccess: (result) => {
        setMarked(result.marked_count);
        setConfirming(false);
        queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/compliance/export/preview", previewKey] });
        queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/trainer-assignments"] });
      },
    });
  }

  const counts = { D1: `${data.d1_form_count} ${data.d1_form_count === 1 ? "образец" : "образеца"}`,
    D6: `${data.d6_column_count} ${data.d6_column_count === 1 ? "месец" : "месеца"} на услугата` };

  return (
    <div className="space-y-4">
      {data.rows.length === 0 ? (
        <p className="rounded-lg border border-border bg-surface p-4 text-sm text-muted">
          Няма одобрени хонорари с плащане през {formatMonth(`${month}-01`)}. Файловете ще бъдат празни
          образци.
        </p>
      ) : (
      <div className="overflow-x-auto rounded-lg border border-border bg-surface">
        <table className="w-full text-sm">
          <caption className="px-3 py-2 text-left text-sm font-medium">
            Хонорари за месеца ({data.rows.length})
          </caption>
          <thead className="border-b border-border bg-canvas text-left text-xs uppercase tracking-wide text-muted">
            <tr>
              <th scope="col" className="px-3 py-2">Обучител</th>
              <th scope="col" className="px-3 py-2">Възлагане</th>
              <th scope="col" className="px-3 py-2">Курс</th>
              <th scope="col" className="px-3 py-2">Месец на услугата</th>
              <th scope="col" className="px-3 py-2">Дата на плащане</th>
              <th scope="col" className="px-3 py-2">Договор подписан</th>
              <th scope="col" className="px-3 py-2">Статус</th>
              <th scope="col" className="px-3 py-2">В D1 / D6</th>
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
                <td className="px-3 py-2"><AssignmentStatusBadge status={row.assignment_status} /></td>
                <td className="px-3 py-2">
                  {row.is_forecast ? (
                    <span className="text-warning">Не — прогноза, неплатен</span>
                  ) : row.in_d1 ? (
                    "Да"
                  ) : (
                    <span className="text-muted">Не — без осигуровки</span>
                  )}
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

      {canMark && (paidCount > 0 || marked !== null) && (
        <div className="space-y-3 rounded-lg border border-border bg-surface p-4 text-sm">
          <h2 className="font-semibold">След подаване към НАП</h2>
          {marked !== null && <p role="status" className="text-success">Отбелязани като отчетени: {marked}.</p>}
          {paidCount > 0 && !confirming && (
            <button type="button" onClick={() => { setMarked(null); setConfirming(true); }}
              className="rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover">
              Отбележи платените като отчетени ({paidCount})
            </button>
          )}
          {confirming && (
            <div className="space-y-3">
              <p>
                {paidCount} {paidCount === 1 ? "платен хонорар става" : "платени хонорара стават"} „Отчетено“.
                {unpaidCount > 0 && ` ${unpaidCount} още неплатени остават, докато не се платят.`} Подадохте ли D1 и D6?
              </p>
              <div className="flex gap-3">
                <button type="button" disabled={markReported.isPending} onClick={markMonth}
                  className="rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover disabled:opacity-60">
                  {markReported.isPending ? "Записване…" : "Да, отбележи"}
                </button>
                <button type="button" onClick={() => setConfirming(false)} className="rounded-md border border-border px-4 py-2">
                  Отказ
                </button>
              </div>
            </div>
          )}
          <FormError message={markReported.error ? apiError(markReported.error)?.message ?? "Не можа да се запише." : null} />
        </div>
      )}
    </div>
  );
}
