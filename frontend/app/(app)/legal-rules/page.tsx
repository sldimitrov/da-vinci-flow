import type { Metadata } from "next";

import { PageHeader } from "@/components/shell/PageHeader";
import { RuleSetList } from "@/features/legal-rules/RuleSetList";

export const metadata: Metadata = { title: "Правни правила" };

export default function LegalRulesPage() {
  return (
    <>
      <PageHeader title="Правни правила" breadcrumbs={["Правни правила"]} />
      <RuleSetList />
    </>
  );
}
