import type { Metadata } from "next";

import { PageHeader } from "@/components/shell/PageHeader";
import { AssignmentList } from "@/features/assignments/AssignmentList";

export const metadata: Metadata = { title: "Възлагания" };

export default function TrainerAssignmentsPage() {
  return (
    <>
      <PageHeader title="Възлагания" breadcrumbs={["Възлагания"]} />
      <AssignmentList />
    </>
  );
}
