import type { components } from "@/lib/api-client/schema";

export type AssignmentStatus = components["schemas"]["TrainerAssignmentStatusEnum"];
export type ContractStatus = components["schemas"]["TrainerContractStatusEnum"];

export const ASSIGNMENT_STATUS_LABELS: Record<AssignmentStatus, string> = {
  DRAFT: "Чернова",
  CONTRACT_READY: "Договор за подпис",
  CONTRACTED: "Договорено",
  ACTIVE: "Активно",
  COMPLETED: "Приключено",
  ACCEPTED: "Прието",
  CALCULATED: "Изчислено",
  READY_FOR_PAYMENT: "За плащане",
  PAID: "Платено",
  REPORTED: "Отчетено",
  CANCELLED: "Анулирано",
};

export const ASSIGNMENT_STATUS_TONES: Record<AssignmentStatus, string> = {
  DRAFT: "border-border bg-canvas text-neutral",
  CONTRACT_READY: "border-warning/30 bg-warning/5 text-warning",
  CONTRACTED: "border-primary/30 bg-primary-soft text-primary",
  ACTIVE: "border-primary/30 bg-primary-soft text-primary",
  COMPLETED: "border-success/30 bg-success/5 text-success",
  ACCEPTED: "border-success/30 bg-success/5 text-success",
  CALCULATED: "border-success/30 bg-success/5 text-success",
  READY_FOR_PAYMENT: "border-success/30 bg-success/5 text-success",
  PAID: "border-success/30 bg-success/5 text-success",
  REPORTED: "border-success/30 bg-success/5 text-success",
  CANCELLED: "border-danger/30 bg-danger/5 text-danger",
};

/** The Process B steps in the ADR-0002 order (fee and contract after the course), for the progress bar. */
export const ASSIGNMENT_STEPS: AssignmentStatus[] = [
  "DRAFT", "ACTIVE", "COMPLETED", "ACCEPTED", "CALCULATED", "CONTRACT_READY", "CONTRACTED",
  "READY_FOR_PAYMENT", "PAID", "REPORTED",
];

export const CONTRACT_STATUS_LABELS: Record<ContractStatus, string> = {
  DRAFT: "Чернова",
  SIGNED: "Подписан",
  SUPERSEDED: "Заменен",
  TERMINATED: "Прекратен",
  CANCELLED: "Анулиран",
};

/** Why the next step can't run yet (codes from the API), in plain language. */
export const ASSIGNMENT_BLOCKER_LABELS: Record<string, string> = {
  SERVICE_NOT_STARTED: "Периодът на услугата още не е започнал — активирането е възможно от началната дата.",
  DECLARATION_NOT_CONFIRMED: "Декларацията за осигурителен статус още не е потвърдена — хонорарът не може да се изчисли.",
  FEE_SHARES_NOT_100: "Дяловете на обучителите по курса не са общо 100% — коригирайте ги преди изчисляването.",
};

export type AcceptanceStatus = components["schemas"]["AcceptanceStatusEnum"];
export type CalculationStatus = components["schemas"]["FeeCalculationStatusEnum"];

export const ACCEPTANCE_RESULT_LABELS: Record<AcceptanceStatus, string> = {
  DRAFT: "В процес",
  ACCEPTED: "Прието без забележки",
  ACCEPTED_WITH_REMARKS: "Прието със забележки",
  REJECTED: "Не е прието",
  SUPERSEDED: "Заменено",
};

export const CALCULATION_STATUS_LABELS: Record<CalculationStatus, string> = {
  DRAFT: "Чернова — чака одобрение",
  APPROVED: "Одобрено",
  SUPERSEDED: "Заменено",
  VOID: "Анулирано",
};
