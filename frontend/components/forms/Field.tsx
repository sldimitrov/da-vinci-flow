import type { ReactNode } from "react";

/** Input classes, with the error border when the field has an error. */
export function inputClass(error?: string) {
  return `w-full rounded-md border bg-surface px-3 py-2 ${error ? "border-danger" : "border-border"}`;
}

/** A labelled form field with its error message underneath (spec 12 §16: real labels, linked errors). */
export function Field({ id, label, error, children }: { id: string; label: string; error?: string; children: ReactNode }) {
  return (
    <div className="space-y-1">
      <label htmlFor={id} className="block text-sm font-medium">{label}</label>
      {children}
      {error && <p id={`${id}-error`} className="text-sm text-danger">{error}</p>}
    </div>
  );
}

export function FormError({ message }: { message: string | null }) {
  if (!message) return null;
  return (
    <p role="alert" className="rounded-md border border-danger/30 bg-danger/5 px-3 py-2 text-sm text-danger">{message}</p>
  );
}
