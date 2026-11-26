import type { Metadata } from "next";

import { PageHeader } from "@/components/shell/PageHeader";
import { CompanySettings } from "@/features/company/CompanySettings";

export const metadata: Metadata = { title: "Потребители и настройки" };

export default function SettingsPage() {
  return (
    <>
      <PageHeader title="Потребители и настройки" breadcrumbs={["Система", "Потребители и настройки"]} />
      <CompanySettings />
    </>
  );
}
