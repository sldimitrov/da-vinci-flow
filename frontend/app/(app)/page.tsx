import type { Metadata } from "next";

import { PageHeader } from "@/components/shell/PageHeader";
import { ActionQueues } from "@/features/dashboard/ActionQueues";

export const metadata: Metadata = { title: "Табло" };

export default function DashboardPage() {
  return (
    <>
      <PageHeader title="Табло" breadcrumbs={["Начало", "Табло"]} />
      <ActionQueues />
    </>
  );
}
