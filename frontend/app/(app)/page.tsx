import type { Metadata } from "next";

import { PageHeader } from "@/components/shell/PageHeader";
import { BackendStatus } from "@/components/system/BackendStatus";

export const metadata: Metadata = { title: "Табло" };

export default function DashboardPage() {
  return (
    <>
      <PageHeader title="Табло" breadcrumbs={["Начало", "Табло"]} />
      <p className="mb-4 text-muted">
        Таблото ще показва следващите действия по курсове, обучители и плащания.
      </p>
      <BackendStatus />
    </>
  );
}
