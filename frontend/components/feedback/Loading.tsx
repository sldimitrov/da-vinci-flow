/** A small spinning ring; inherits the text colour. */
export function Spinner({ className = "size-4" }: { className?: string }) {
  return (
    <svg viewBox="0 0 24 24" fill="none" aria-hidden="true" className={`animate-spin ${className}`}>
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeWidth="3" className="opacity-20" />
      <path d="M21 12a9 9 0 0 0-9-9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

/** "Loading…" with a spinner. `page` centres it in the content area for whole-page loads. */
export function Loading({ label = "Зареждане…", page = false, className = "" }: {
  label?: string; page?: boolean; className?: string;
}) {
  return (
    <div role="status"
      className={`flex items-center gap-2 text-sm text-muted ${page ? "justify-center py-16" : ""} ${className}`}>
      <Spinner className={page ? "size-6 text-primary" : "size-4 text-primary"} />
      <span>{label}</span>
    </div>
  );
}
