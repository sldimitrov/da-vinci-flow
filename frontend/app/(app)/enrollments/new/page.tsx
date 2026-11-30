import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/shell/PageHeader";
import { EnrollmentCreateForm } from "@/features/enrollments/EnrollmentCreateForm";

export const metadata: Metadata = { title: "Ново записване" };

export default function NewEnrollmentPage() {
  return (
    <>
      <PageHeader title="Ново записване" breadcrumbs={["Записвания", "Ново"]} />
      {/* The form reads ?course_id= and ?participant_id= from the URL. */}
      <Suspense>
        <EnrollmentCreateForm />
      </Suspense>
    </>
  );
}
