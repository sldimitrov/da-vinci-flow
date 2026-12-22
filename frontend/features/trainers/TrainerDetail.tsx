"use client";

import { useQueryClient } from "@tanstack/react-query";
import Link from "next/link";
import { useState } from "react";

import { Loading } from "@/components/feedback/Loading";
import { PageHeader } from "@/components/shell/PageHeader";
import { AssignmentTable } from "@/features/assignments/AssignmentTable";
import { api } from "@/lib/api-client/client";
import { apiError } from "@/lib/api-client/errors";
import { useHasPermission } from "@/lib/auth/permissions";
import { formatDate } from "@/lib/formatting";

import { TrainerForm, toTrainerUpdateBody } from "./TrainerForm";
import { TrainerStatusBadge } from "./TrainerStatusBadge";

const MISSING_LABELS = { personal_id: "ЕГН / ЛНЧ", payout_iban: "IBAN", address: "адрес" } as const;

export function TrainerDetail({ trainerId }: { trainerId: string }) {
  const queryClient = useQueryClient();
  const params = { params: { path: { trainer_id: trainerId } } };
  const { data: trainer, error, isPending } = api.useQuery("get", "/api/v1/trainers/{trainer_id}", params);
  const update = api.useMutation("patch", "/api/v1/trainers/{trainer_id}");
  const [editing, setEditing] = useState(false);
  const canAssign = useHasPermission("ASSIGNMENT_WRITE");

  if (isPending) return <Loading page />;
  if (error || !trainer) {
    return <p className="text-danger" role="alert">
      {apiError(error)?.code === "NOT_FOUND" ? "Обучителят не е намерен." : "Обучителят не можа да се зареди."}
    </p>;
  }

  const canUpdate = trainer.allowed_actions.includes("update");

  return (
    <>
      <PageHeader
        title={trainer.full_name}
        breadcrumbs={["Обучители", trainer.code]}
        actions={canUpdate && !editing && (
          <button type="button" onClick={() => { update.reset(); setEditing(true); }}
            className="rounded-md border border-primary px-4 py-2 font-medium text-primary hover:bg-primary-soft">
            Редактирай
          </button>
        )}
      />

      {trainer.missing_identity.length > 0 && (
        <p role="alert" className="mb-4 max-w-3xl rounded-md border border-warning/30 bg-warning/5 px-4 py-3 text-sm text-warning">
          Липсва {trainer.missing_identity.map((f) => MISSING_LABELS[f]).join(", ")}.
          Попълнете {trainer.missing_identity.length > 1 ? "ги" : "го"} с „Редактирай“ — без тях не може да се подготви договор.
        </p>
      )}

      {editing ? (
        <TrainerForm
          initial={trainer}
          submitLabel="Запази" pendingLabel="Запазване…" fallbackError="Промените не можаха да бъдат запазени."
          isPending={update.isPending} error={update.error} onCancel={() => setEditing(false)}
          onSubmit={(values) => update.mutate({ ...params, body: toTrainerUpdateBody(values) }, {
            onSuccess: (updated) => {
              queryClient.setQueryData(["get", "/api/v1/trainers/{trainer_id}", params], updated);
              queryClient.invalidateQueries({ queryKey: ["get", "/api/v1/trainers"] });
              setEditing(false);
            },
          })}
        />
      ) : (
        <dl className="mb-6 grid max-w-3xl grid-cols-[12rem_1fr] gap-x-6 gap-y-3 rounded-lg border border-border bg-surface p-6 text-sm">
          <dt className="text-muted">Код</dt><dd className="font-mono">{trainer.code}</dd>
          <dt className="text-muted">Статус</dt><dd><TrainerStatusBadge status={trainer.status} /></dd>
          <dt className="text-muted">Адрес</dt><dd className="whitespace-pre-line">{trainer.address}</dd>
          <dt className="text-muted">Имейл</dt><dd>{trainer.email ?? "—"}</dd>
          <dt className="text-muted">Телефон</dt><dd>{trainer.phone ?? "—"}</dd>
          <dt className="text-muted">{trainer.personal_id_type === "LNCH" ? "ЛНЧ" : "ЕГН"}</dt>
          <dd className="font-mono">{trainer.personal_id_masked ?? "—"}</dd>
          <dt className="text-muted">IBAN</dt><dd className="font-mono">{trainer.payout_iban_masked ?? "—"}</dd>
          <dt className="text-muted">Създаден</dt><dd>{formatDate(trainer.created_at)}</dd>
        </dl>
      )}

      <div className="mb-2 mt-8 flex max-w-5xl items-center justify-between">
        <h2 className="text-base font-semibold text-primary">Възлагания</h2>
        {canAssign && trainer.status === "ACTIVE" && (
          <Link href={`/trainer-assignments/new?trainer_id=${trainer.id}`}
            className="rounded-md border border-primary px-3 py-1.5 text-sm font-medium text-primary hover:bg-primary-soft">
            + Ново възлагане
          </Link>
        )}
      </div>
      <div className="max-w-5xl">
        <AssignmentTable trainerId={trainer.id} />
      </div>
    </>
  );
}
