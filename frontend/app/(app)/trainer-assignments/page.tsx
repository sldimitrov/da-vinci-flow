import type { Metadata } from "next";
import { Suspense } from "react";

import { PageHeader } from "@/components/shell/PageHeader";
import { AssignmentList } from "@/features/assignments/AssignmentList";

export const metadata: Metadata = { title: "Възлагания" };

export default function TrainerAssignmentsPage() {
  return (
    <>
      <PageHeader title="Възлагания" breadcrumbs={["Възлагания"]} />
      {/* The list reads ?status= from the URL, which needs a Suspense boundary. */}
      <Suspense>
        <AssignmentList />
      </Suspense>
    </>
  );
}
