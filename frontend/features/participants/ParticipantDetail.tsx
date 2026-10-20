"use client";

import { Loading } from "@/components/feedback/Loading";
import { PageHeader } from "@/components/shell/PageHeader";
import { EnrollmentTable } from "@/features/enrollments/EnrollmentTable";
import { api } from "@/lib/api-client/client";
import { apiError } from "@/lib/api-client/errors";

export function ParticipantDetail({ participantId }: { participantId: string }) {
  const { data: participant, error, isPending } = api.useQuery("get", "/api/v1/participants/{participant_id}", {
    params: { path: { participant_id: participantId } },
  });

  if (isPending) return <Loading page />;
  if (error || !participant) {
    return <p className="text-danger" role="alert">
      {apiError(error)?.code === "NOT_FOUND" ? "Курсистът не е намерен." : "Курсистът не можа да се зареди."}
    </p>;
  }

  return (
    <>
      <PageHeader title={participant.full_name} breadcrumbs={["Курсисти", participant.code]} />
      <dl className="mb-6 grid max-w-3xl grid-cols-[12rem_1fr] gap-x-6 gap-y-3 rounded-lg border border-border bg-surface p-6 text-sm">
        <dt className="text-muted">Код</dt><dd className="font-mono">{participant.code}</dd>
        <dt className="text-muted">Имейл</dt><dd>{participant.email ?? "—"}</dd>
        <dt className="text-muted">Телефон</dt><dd>{participant.phone ?? "—"}</dd>
      </dl>
      <h2 className="mb-2 text-base font-semibold text-primary">Записвания</h2>
      <EnrollmentTable participantId={participantId} />
    </>
  );
}
