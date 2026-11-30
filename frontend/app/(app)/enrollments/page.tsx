import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/shell/PageHeader";
import { EnrollmentList } from "@/features/enrollments/EnrollmentList";

export const metadata: Metadata = { title: "Записвания" };

export default function EnrollmentsPage() {
  return (
    <>
      <PageHeader title="Записвания" breadcrumbs={["Записвания"]} />
      {/* The list reads its starting filters from the URL, which needs a Suspense boundary. */}
      <Suspense>
        <EnrollmentList />
      </Suspense>
    </>
  );
}
