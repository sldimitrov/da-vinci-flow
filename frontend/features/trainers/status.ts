import type { components } from "@/lib/api-client/schema";

export type TrainerStatus = components["schemas"]["TrainerStatusEnum"];

export const TRAINER_STATUS_LABELS: Record<TrainerStatus, string> = {
  ACTIVE: "Активен",
  INACTIVE: "Неактивен",
  ARCHIVED: "Архивиран",
};

export const TRAINER_STATUS_TONES: Record<TrainerStatus, string> = {
  ACTIVE: "border-success/30 bg-success/5 text-success",
  INACTIVE: "border-border bg-canvas text-neutral",
  ARCHIVED: "border-border bg-canvas text-muted",
};
