import type { Metadata } from "next";

import { PageHeader } from "@/components/shell/PageHeader";
import { ComplianceExports } from "@/features/compliance/ComplianceExports";

export const metadata: Metadata = { title: "Отчетност" };

export default function CompliancePage() {
  return (
    <>
      <PageHeader title="Отчетност към НАП" breadcrumbs={["Обучители и хонорари", "Отчетност"]} />
      <ComplianceExports />
    </>
  );
}
