import type { components } from "@/lib/api-client/schema";

type ErrorResponse = components["schemas"]["ErrorResponse"];

/** The spec 06 error object from a failed request, if the server sent one. */
export function apiError(error: unknown): ErrorResponse["error"] | null {
  if (error && typeof error === "object" && "error" in error) {
    return (error as ErrorResponse).error;
  }
  return null;
}

/** Field name → message, from the error's field_errors (422 responses). */
export function fieldErrors(error: unknown): Record<string, string> {
  const result: Record<string, string> = {};
  for (const item of apiError(error)?.field_errors ?? []) {
    result[item.field] ??= item.message;
  }
  return result;
}
