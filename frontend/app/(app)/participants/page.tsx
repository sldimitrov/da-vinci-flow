import type { Metadata } from "next";

import { PageHeader } from "@/components/shell/PageHeader";
import { ParticipantList } from "@/features/participants/ParticipantList";

export const metadata: Metadata = { title: "Курсисти" };

export default function ParticipantsPage() {
  return (
    <>
      <PageHeader title="Курсисти" breadcrumbs={["Курсисти"]} />
      <ParticipantList />
    </>
  );
}
