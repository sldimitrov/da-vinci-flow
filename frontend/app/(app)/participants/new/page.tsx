import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/shell/PageHeader";
import { ParticipantForm } from "@/features/participants/ParticipantForm";

export const metadata: Metadata = { title: "Нов курсист" };

export default function NewParticipantPage() {
  return (
    <>
      <PageHeader title="Нов курсист" breadcrumbs={["Курсисти", "Нов курсист"]} />
      {/* The form reads ?next= from the URL, which needs a Suspense boundary. */}
      <Suspense>
        <ParticipantForm />
      </Suspense>
    </>
  );
}
