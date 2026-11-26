import { ENROLLMENT_STATUS_LABELS, ENROLLMENT_STATUS_TONES, type EnrollmentStatus } from "./status";

export function EnrollmentStatusBadge({ status }: { status: EnrollmentStatus }) {
  return (
    <span className={`inline-block rounded border px-2 py-0.5 text-xs font-semibold ${ENROLLMENT_STATUS_TONES[status]}`}>
      {ENROLLMENT_STATUS_LABELS[status]}
    </span>
  );
}
