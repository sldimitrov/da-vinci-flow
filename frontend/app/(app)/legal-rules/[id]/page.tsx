import type { Metadata } from "next";

import { RuleSetDetail } from "@/features/legal-rules/RuleSetDetail";

export const metadata: Metadata = { title: "Правни правила" };

export default async function LegalRuleSetPage(props: PageProps<"/legal-rules/[id]">) {
  const { id } = await props.params;
  return <RuleSetDetail ruleSetId={id} />;
}
