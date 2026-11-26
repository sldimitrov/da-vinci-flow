import type { Metadata } from "next";

import { PageHeader } from "@/components/shell/PageHeader";
import { AuditEventList } from "@/features/audit/AuditEventList";

export const metadata: Metadata = { title: "Одит" };

export default function AuditPage() {
  return (
    <>
      <PageHeader title="Одит" breadcrumbs={["Система", "Одит"]} />
      <AuditEventList />
    </>
  );
}
