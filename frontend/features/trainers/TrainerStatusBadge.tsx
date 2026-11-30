import { TRAINER_STATUS_LABELS, TRAINER_STATUS_TONES, type TrainerStatus } from "./status";

export function TrainerStatusBadge({ status }: { status: TrainerStatus }) {
  return (
    <span className={`inline-block rounded border px-2 py-0.5 text-xs font-semibold ${TRAINER_STATUS_TONES[status]}`}>
      {TRAINER_STATUS_LABELS[status]}
    </span>
  );
}
