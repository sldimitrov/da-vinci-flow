import type { components } from "@/lib/api-client/schema";

export type EnrollmentStatus = components["schemas"]["EnrollmentStatusEnum"];

export const ENROLLMENT_STATUS_LABELS: Record<EnrollmentStatus, string> = {
  DRAFT: "Чернова",
  ACTIVE: "Активно",
  CANCELLED: "Анулирано",
  CLOSED: "Приключено",
};

export const ENROLLMENT_STATUS_TONES: Record<EnrollmentStatus, string> = {
  DRAFT: "border-border bg-canvas text-neutral",
  ACTIVE: "border-primary/30 bg-primary-soft text-primary",
  CANCELLED: "border-danger/30 bg-danger/5 text-danger",
  CLOSED: "border-success/30 bg-success/5 text-success",
};

/** What still blocks activation (codes from the API), in plain language. */
export const BLOCKER_LABELS: Record<string, string> = {
  PRICE_MISSING: "Няма зададена цена.",
  PAYMENT_PLAN_MISSING: "Няма план за плащане.",
  PLAN_TOTAL_MISMATCH: "Сборът на вноските не съвпада с договорената цена.",
  COURSE_NOT_OPEN: "Курсът не приема записвания.",
  PARTICIPANT_NOT_ACTIVE: "Курсистът е архивиран.",
  NOT_DRAFT: "Записването вече е активирано.",
};

export type InstallmentState = components["schemas"]["InstallmentStateEnum"];
export type PaymentStatus = components["schemas"]["PaymentStatusEnum"];

export const INSTALLMENT_STATE_LABELS: Record<InstallmentState, string> = {
  PAID: "Платена",
  DUE: "Предстои",
  OVERDUE: "Просрочена",
};

export const INSTALLMENT_STATE_TONES: Record<InstallmentState, string> = {
  PAID: "border-success/30 bg-success/5 text-success",
  DUE: "border-border bg-canvas text-neutral",
  OVERDUE: "border-danger/30 bg-danger/5 text-danger",
};

export const PAYMENT_STATUS_LABELS: Record<PaymentStatus, string> = {
  UNPAID: "Неплатено",
  PARTIAL: "Частично платено",
  PAID: "Платено изцяло",
};
