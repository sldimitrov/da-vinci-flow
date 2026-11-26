import { STATUS_LABELS, STATUS_TONES, type CourseStatus } from "./status";

export function CourseStatusBadge({ status }: { status: CourseStatus }) {
  return (
    <span className={`inline-block rounded border px-2 py-0.5 text-xs font-semibold ${STATUS_TONES[status]}`}>
      {STATUS_LABELS[status]}
    </span>
  );
}
