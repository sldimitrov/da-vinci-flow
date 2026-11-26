import type { Metadata } from "next";

import { PageHeader } from "@/components/shell/PageHeader";
import { DownloadHistory } from "@/features/documents/DownloadHistory";

export const metadata: Metadata = { title: "Документи" };

export default function DocumentsPage() {
  return (
    <>
      <PageHeader title="Документи" breadcrumbs={["Система", "Документи"]} />
      <DownloadHistory />
    </>
  );
}
