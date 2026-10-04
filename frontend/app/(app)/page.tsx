import type { Metadata } from "next";

import { PageHeader } from "@/components/shell/PageHeader";

export const metadata: Metadata = { title: "Табло" };

export default function DashboardPage() {
  return (
    <>
      <PageHeader title="Табло" breadcrumbs={["Начало", "Табло"]} />
      <p className="text-muted">
        Таблото ще показва следващите действия по курсове, обучители и плащания.
      </p>
    </>
  );
}
