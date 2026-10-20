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

/** The Process B steps in order (spec 03 §3.1), for the progress bar. Display only. */
export const ASSIGNMENT_STEPS: AssignmentStatus[] = [
  "DRAFT", "CONTRACT_READY", "CONTRACTED", "ACTIVE", "COMPLETED",
  "ACCEPTED", "CALCULATED", "READY_FOR_PAYMENT", "PAID", "REPORTED",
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
};
