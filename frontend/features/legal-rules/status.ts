import type { components } from "@/lib/api-client/schema";

export type RuleSetStatus = components["schemas"]["LegalRuleSetStatusEnum"];

export const RULE_SET_STATUS_LABELS: Record<RuleSetStatus, string> = {
  DRAFT: "Чернова",
  ACTIVE: "Активна",
  RETIRED: "Заменена",
};

export const RULE_SET_STATUS_TONES: Record<RuleSetStatus, string> = {
  DRAFT: "border-warning/30 bg-warning/5 text-warning",
  ACTIVE: "border-success/30 bg-success/5 text-success",
  RETIRED: "border-border bg-canvas text-muted",
};

export const COHORT_LABELS: Record<string, string> = {
  ANY: "Всички",
  AFTER_1959: "Родени след 1959 г.",
  BEFORE_1960: "Родени преди 1960 г.",
};
