import { ASSIGNMENT_STATUS_LABELS, ASSIGNMENT_STATUS_TONES, type AssignmentStatus } from "./status";

export function AssignmentStatusBadge({ status }: { status: AssignmentStatus }) {
  return (
    <span className={`inline-block whitespace-nowrap rounded border px-2 py-0.5 text-xs font-semibold ${ASSIGNMENT_STATUS_TONES[status]}`}>
      {ASSIGNMENT_STATUS_LABELS[status]}
    </span>
  );
}
