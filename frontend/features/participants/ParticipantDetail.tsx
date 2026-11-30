"use client";

import Link from "next/link";

import { Loading } from "@/components/feedback/Loading";
import { PageHeader } from "@/components/shell/PageHeader";
import { EnrollmentTable } from "@/features/enrollments/EnrollmentTable";
import { api } from "@/lib/api-client/client";
import { apiError } from "@/lib/api-client/errors";
import { useHasPermission } from "@/lib/auth/permissions";

export function ParticipantDetail({ participantId }: { participantId: string }) {
  const canEnroll = useHasPermission("PARTICIPANT_WRITE");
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
      <div className="mb-2 flex max-w-3xl items-center justify-between gap-3">
        <h2 className="text-base font-semibold text-primary">Записвания</h2>
        {canEnroll && participant.status === "ACTIVE" && (
          <Link href={`/enrollments/new?participant_id=${participant.id}`}
            className="rounded-md bg-primary px-4 py-2 text-sm font-medium text-white hover:bg-primary-hover">
            + Запиши в курс
          </Link>
        )}
      </div>
      <EnrollmentTable participantId={participantId} />
    </>
  );
}
