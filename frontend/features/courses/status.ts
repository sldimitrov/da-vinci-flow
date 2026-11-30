import type { components } from "@/lib/api-client/schema";

export type CourseStatus = components["schemas"]["CourseStatusEnum"];
export type CourseAction = "open" | "start" | "complete" | "cancel" | "archive";

export const STATUS_LABELS: Record<CourseStatus, string> = {
  DRAFT: "Чернова",
  OPEN: "Отворен",
  ACTIVE: "Активен",
  COMPLETED: "Приключен",
  CANCELLED: "Отменен",
  ARCHIVED: "Архивиран",
};

/** Semantic colors from spec 12 §5; the badge always shows the text too. */
export const STATUS_TONES: Record<CourseStatus, string> = {
  DRAFT: "border-border bg-canvas text-neutral",
  OPEN: "border-primary/30 bg-primary-soft text-primary",
  ACTIVE: "border-primary/30 bg-primary-soft text-primary",
  COMPLETED: "border-success/30 bg-success/5 text-success",
  CANCELLED: "border-danger/30 bg-danger/5 text-danger",
  ARCHIVED: "border-border bg-canvas text-neutral",
};

export const ACTION_LABELS: Record<CourseAction, string> = {
  open: "Отвори за записване",
  start: "Стартирай",
  complete: "Приключи",
  cancel: "Отмени курса",
  archive: "Архивирай",
};
