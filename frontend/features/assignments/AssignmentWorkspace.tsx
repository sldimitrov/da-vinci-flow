"use client";

import { useQueryClient } from "@tanstack/react-query";
import { FileDown } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Loading } from "@/components/feedback/Loading";
import { Field, FormError, inputClass } from "@/components/forms/Field";
import { PageHeader } from "@/components/shell/PageHeader";
import { api } from "@/lib/api-client/client";
import { apiError, fieldErrors } from "@/lib/api-client/errors";
import type { components } from "@/lib/api-client/schema";
import { formatDate, formatMoney } from "@/lib/formatting";

import { AcceptanceSection } from "./AcceptanceSection";
import { AssignmentStatusBadge } from "./AssignmentStatusBadge";
import { localToday } from "./dates";
import { DeclarationSection } from "./DeclarationSection";
import { FeeSection } from "./FeeSection";
import { PaymentSection } from "./PaymentSection";
import {
  ASSIGNMENT_BLOCKER_LABELS,
  ASSIGNMENT_STATUS_LABELS,
  ASSIGNMENT_STEPS,
  CONTRACT_STATUS_LABELS,
} from "./status";

type Assignment = components["schemas"]["TrainerAssignmentDetail"];

export function AssignmentWorkspace({ assignmentId }: { assignmentId: string }) {
  const params = { params: { path: { assignment_id: assignmentId } } };
  const { data: assignment, error, isPending } = api.useQuery("get", "/api/v1/trainer-assignments/{assignment_id}", params);

  if (isPending) return <Loading page />;
  if (error || !assignment) {
    return <p className="text-danger" role="alert">
      {apiError(error)?.code === "NOT_FOUND" ? "Възлагането не е намерено." : "Възлагането не можа да се зареди."}
    </p>;
  }
  // Remount the forms whenever the server data changes, so they start from what was saved.
  return <Workspace key={`${assignment.lock_version}`} assignment={assignment} queryParams={params} />;
}

function Workspace({ assignment, queryParams }: { assignment: Assignment; queryParams: object }) {
  const queryClient = useQueryClient();
  const [message, setMessage] = useState<string | null>(null);
  const [cancelling, setCancelling] = useState(false);
  const [reason, setReason] = useState("");

  const path = { assignment_id: assignment.id };
  const activate = api.useMutation("post", "/api/v1/trainer-assignments/{assignment_id}/activate");
  const complete = api.useMutation("post", "/api/v1/trainer-assignments/{assignment_id}/complete");
  const cancel = api.useMutation("post", "/api/v1/trainer-assignments/{assignment_id}/cancel");
  const busy = activate.isPending || complete.isPending || cancel.isPending;
  const can = (action: Assignment["allowed_actions"][number]) => assignment.allowed_actions.includes(action);

  function saved(updated: Assignment) {
    queryClient.setQueryData(["get", "/api/v1/trainer-assignments/{assignment_id}", queryParams], updated);
    queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/trainer-assignments"] });
  }

  async function run(mutation: () => Promise<Assignment>, fallback: string) {
    setMessage(null);
    try {
      saved(await mutation());
    } catch (failure) {
      setMessage(apiError(failure)?.message ?? fallback);
      queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/trainer-assignments/{assignment_id}", queryParams] });
    }
  }

  return (
    <>
      <PageHeader
        title={`${assignment.trainer.full_name} · ${assignment.course.name}`}
        breadcrumbs={["Възлагания", assignment.code]}
        actions={<>
          {can("activate") && (
            <button type="button" disabled={busy} onClick={() => run(() => activate.mutateAsync({ params: { path } }),
              "Възлагането не можа да бъде активирано.")}
              className="rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover disabled:opacity-60">
              {activate.isPending ? "Активиране…" : "Активирай"}
            </button>
          )}
          {can("complete") && (
            <button type="button" disabled={busy} onClick={() => run(() => complete.mutateAsync({ params: { path } }),
              "Възлагането не можа да бъде приключено.")}
              className="rounded-md bg-success px-4 py-2 font-medium text-white hover:opacity-90 disabled:opacity-60">
              {complete.isPending ? "Приключване…" : "Потвърди приключване"}
            </button>
          )}
          {can("cancel") && !cancelling && (
            <button type="button" onClick={() => setCancelling(true)}
              className="rounded-md border border-danger/40 px-4 py-2 font-medium text-danger hover:bg-danger/5">
              Анулирай
            </button>
          )}
        </>}
      />

      <Progress status={assignment.status} />
      <FormError message={message} />

      {assignment.blockers.length > 0 && (
        <div className="my-4 max-w-3xl rounded-md border border-warning/30 bg-warning/5 px-4 py-3 text-sm text-warning">
          <ul className="ml-5 list-disc">
            {assignment.blockers.map((b) => <li key={b}>{ASSIGNMENT_BLOCKER_LABELS[b] ?? b}</li>)}
          </ul>
        </div>
      )}

      {cancelling && (
        <section className="my-4 max-w-3xl space-y-3 rounded-lg border border-danger/30 bg-surface p-4">
          <Field id="cancel_reason" label="Причина за анулиране" error={fieldErrors(cancel.error).reason}>
            <input id="cancel_reason" autoFocus value={reason} onChange={(e) => setReason(e.target.value)} maxLength={1000}
              className={inputClass(fieldErrors(cancel.error).reason)} />
          </Field>
          <p className="text-xs text-muted">Анулиране е възможно само преди курсът да започне. Историята се запазва.</p>
          <div className="flex gap-3">
            <button type="button" disabled={busy || !reason.trim()}
              onClick={() => run(() => cancel.mutateAsync({ params: { path }, body: { reason } }), "Възлагането не можа да бъде анулирано.")}
              className="rounded-md bg-danger px-4 py-2 text-sm font-medium text-white hover:opacity-90 disabled:opacity-60">
              {cancel.isPending ? "Анулиране…" : "Потвърди анулиране"}
            </button>
            <button type="button" onClick={() => setCancelling(false)} className="rounded-md border border-border px-4 py-2 text-sm">Отказ</button>
          </div>
        </section>
      )}

      <dl className="my-6 grid max-w-3xl grid-cols-[12rem_1fr] gap-x-6 gap-y-3 rounded-lg border border-border bg-surface p-6 text-sm">
        <dt className="text-muted">Статус</dt><dd><AssignmentStatusBadge status={assignment.status} /></dd>
        <dt className="text-muted">Обучител</dt>
        <dd><Link href={`/trainers/${assignment.trainer.id}`} className="text-primary hover:underline">
          {assignment.trainer.full_name}</Link> <span className="text-muted">{assignment.trainer.code}</span></dd>
        <dt className="text-muted">Курс</dt>
        <dd><Link href={`/courses/${assignment.course.id}`} className="text-primary hover:underline">
          {assignment.course.code} {assignment.course.name}</Link></dd>
        <dt className="text-muted">Период на услугата</dt>
        <dd>{formatDate(assignment.service_start_date)} – {formatDate(assignment.service_end_date)}</dd>
        {assignment.assignment_label && <><dt className="text-muted">Описание</dt><dd>{assignment.assignment_label}</dd></>}
        {assignment.completed_at && <><dt className="text-muted">Приключено на</dt><dd>{formatDate(assignment.completed_at)}</dd></>}
      </dl>

      {/* In the ADR-0002 order: declaration any time, then acceptance, fee and contract after the course. */}
      <div className="space-y-6">
        <DeclarationSection assignment={assignment} onSaved={saved} />
        <AcceptanceSection assignment={assignment} onSaved={saved} />
        <FeeSection assignment={assignment} onSaved={saved} />
        <ContractSection assignment={assignment} onSaved={saved} />
        <PaymentSection assignment={assignment} onSaved={saved} />
      </div>
    </>
  );
}

/** Where the assignment is in the Process B steps. Cancelled shows the steps greyed out. */
function Progress({ status }: { status: Assignment["status"] }) {
  const current = ASSIGNMENT_STEPS.indexOf(status);
  const cancelled = status === "CANCELLED";
  return (
    <ol aria-label="Етапи" className="mb-4 flex max-w-5xl flex-wrap gap-1 text-xs">
      {ASSIGNMENT_STEPS.map((step, index) => {
        const tone = cancelled ? "border-border bg-canvas text-muted line-through"
          : index < current ? "border-success/30 bg-success/5 text-success"
            : index === current ? "border-accent bg-accent font-semibold text-accent-ink"
              : "border-border bg-surface text-muted";
        return (
          <li key={step} aria-current={index === current ? "step" : undefined}
            className={`rounded border px-2 py-1 ${tone}`}>{index + 1}. {ASSIGNMENT_STATUS_LABELS[step]}</li>
        );
      })}
      {cancelled && <li className="rounded border border-danger/30 bg-danger/5 px-2 py-1 text-danger">Анулирано</li>}
    </ol>
  );
}

function ContractSection({ assignment, onSaved }: { assignment: Assignment; onSaved: (a: Assignment) => void }) {
  const contract = assignment.contract;
  const canPrepare = assignment.allowed_actions.includes("prepare_contract");
  const canSign = assignment.allowed_actions.includes("sign_contract") && contract?.status === "DRAFT";
  const approved = assignment.calculation?.status === "APPROVED" ? assignment.calculation : null;

  const [dueDays, setDueDays] = useState(contract?.status === "DRAFT" ? String(contract.payment_due_days) : "");
  const [signedOn, setSignedOn] = useState(localToday());
  const prepare = api.useMutation("post", "/api/v1/trainer-assignments/{assignment_id}/contracts");
  const sign = api.useMutation("post", "/api/v1/contracts/{contract_id}/sign");
  const errors = fieldErrors(prepare.error);
  const prepareError = apiError(prepare.error);
  const missingIdentity = prepareError?.code === "CONTRACT_INPUT_INCOMPLETE";
  const failure = prepare.error && !missingIdentity && Object.keys(errors).length === 0
    ? prepareError?.message ?? "Договорът не можа да бъде запазен." : null;
  const signFailure = sign.error ? apiError(sign.error)?.message ?? "Договорът не можа да бъде подписан." : null;

  return (
    <section className="max-w-3xl space-y-4 rounded-lg border border-border bg-surface p-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-base font-semibold text-primary">Договор</h2>
        {contract && (
          // A plain link: the browser downloads the DOCX the backend fills in from the data.
          <a href={`/api/v1/contracts/${contract.id}/document`} download
            className="inline-flex items-center gap-2 rounded-md border border-primary px-3 py-1.5 text-sm font-medium text-primary hover:bg-primary-soft">
            <FileDown aria-hidden="true" className="size-4" />
            Изтегли договор (DOCX)
          </a>
        )}
      </div>

      {contract ? (
        <dl className="grid grid-cols-[12rem_1fr] gap-x-6 gap-y-2 text-sm">
          <dt className="text-muted">Номер</dt><dd className="font-mono">{contract.contract_number} (версия {contract.version_no})</dd>
          <dt className="text-muted">Статус</dt><dd>{CONTRACT_STATUS_LABELS[contract.status]}</dd>
          <dt className="text-muted">Хонорар (бруто)</dt><dd className="font-semibold tabular-nums">{formatMoney(contract.gross_fee, contract.currency)}</dd>
          {approved?.net_amount && <>
            <dt className="text-muted">Нето за получаване</dt>
            <dd className="tabular-nums">{formatMoney(approved.net_amount, approved.currency)} <span className="text-muted">(по изчислението)</span></dd>
          </>}
          <dt className="text-muted">Плащане</dt><dd>до {contract.payment_due_days} дни след приемане на работата</dd>
          <dt className="text-muted">Срок</dt><dd>{formatDate(contract.effective_from)} – {formatDate(contract.effective_to)}</dd>
          {contract.signed_on && <><dt className="text-muted">Подписан на</dt><dd>{formatDate(contract.signed_on)}</dd></>}
        </dl>
      ) : (
        <p className="text-sm text-muted">
          Договорът се подготвя след края на курса, когато хонорарът е изчислен и одобрен.
        </p>
      )}

      {canPrepare && (
        <form className="space-y-3 border-t border-border pt-4" noValidate onSubmit={(e) => {
          e.preventDefault();
          prepare.mutate({ params: { path: { assignment_id: assignment.id } },
            body: { payment_due_days: Number(dueDays) } }, { onSuccess: onSaved });
        }}>
          {approved && (
            <p className="text-sm">
              Хонорар от одобреното изчисление:{" "}
              <span className="font-semibold tabular-nums">{formatMoney(approved.gross_amount, approved.currency)}</span>
            </p>
          )}
          <div className="grid gap-4 sm:grid-cols-2">
            <Field id="payment_due_days" label="Срок за плащане (дни след приемане)" error={errors.payment_due_days}>
              <input id="payment_due_days" type="number" min={0} max={365} value={dueDays} onChange={(e) => setDueDays(e.target.value)}
                className={inputClass(errors.payment_due_days)} />
            </Field>
          </div>
          <FormError message={failure} />
          {missingIdentity && (
            <p role="alert" className="text-sm text-danger">
              Липсват ЕГН / IBAN на обучителя.{" "}
              <Link href={`/trainers/${assignment.trainer.id}`} className="underline">Попълнете ги при обучителя</Link>
              {" "}и опитайте отново.
            </p>
          )}
          <button type="submit" disabled={prepare.isPending || dueDays === ""}
            className="rounded-md border border-primary px-4 py-1.5 text-sm font-medium text-primary hover:bg-primary-soft disabled:opacity-60">
            {prepare.isPending ? "Запазване…" : contract?.status === "DRAFT" ? "Запази промените" : "Подготви договор"}
          </button>
        </form>
      )}

      {canSign && contract && (
        <div className="flex flex-wrap items-end gap-4 border-t border-border pt-4">
          <label className="text-sm">
            <span className="mb-1 block text-muted">Подписан на</span>
            <input type="date" value={signedOn} max={localToday()} onChange={(e) => setSignedOn(e.target.value)}
              className="rounded-md border border-border px-2 py-1" />
          </label>
          <button type="button" disabled={sign.isPending || !signedOn}
            onClick={() => sign.mutate({ params: { path: { contract_id: contract.id } }, body: { signed_on: signedOn } }, { onSuccess: onSaved })}
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-hover disabled:opacity-60">
            {sign.isPending ? "Записване…" : "Отбележи като подписан"}
          </button>
          <FormError message={signFailure} />
        </div>
      )}
    </section>
  );
}
