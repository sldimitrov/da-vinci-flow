import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/shell/PageHeader";
import { AssignmentCreateForm } from "@/features/assignments/AssignmentCreateForm";

export const metadata: Metadata = { title: "Ново възлагане" };

export default function NewTrainerAssignmentPage() {
  return (
    <>
      <PageHeader title="Ново възлагане" breadcrumbs={["Възлагания", "Ново възлагане"]} />
      {/* The form reads ?trainer_id= / ?course_id= from the URL, which needs a Suspense boundary. */}
      <Suspense>
        <AssignmentCreateForm />
      </Suspense>
    </>
  );
}
