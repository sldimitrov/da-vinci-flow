"use client";

import { api } from "@/lib/api-client/client";
import { apiError } from "@/lib/api-client/errors";

/** Shows whether the frontend can reach the backend and the backend is ready. */
export function BackendStatus() {
  // No retry: a 503 is the answer here, retrying only delays showing it.
  const { data, error, isPending } = api.useQuery("get", "/api/v1/health/ready", {}, { retry: false });

  if (isPending) {
    return <Status tone="neutral" label="Проверка на връзката с бекенда…" />;
  }
  if (data) {
    return <Status tone="success" label="Бекенд: свързан" />;
  }
  // 503 from the backend: reachable but not ready (e.g. migrations missing).
  // apiError: a proxy failure gives a plain-text body, which means "no connection" below.
  const failure = apiError(error);
  if (failure) {
    const checks = failure.details?.checks as Record<string, string> | undefined;
    const failing = checks ? Object.entries(checks).filter(([, value]) => value !== "ok") : [];
    return (
      <Status
        tone="warning"
        label={`Бекенд: не е готов${failing.length ? ` (${failing.map(([name, value]) => `${name}: ${value}`).join(", ")})` : ""}`}
      />
    );
  }
  return <Status tone="danger" label="Бекенд: няма връзка" />;
}

const TONES = {
  neutral: "border-border text-neutral",
  success: "border-success/30 bg-success/5 text-success",
  warning: "border-warning/30 bg-warning/5 text-warning",
  danger: "border-danger/30 bg-danger/5 text-danger",
} as const;

function Status({ tone, label }: { tone: keyof typeof TONES; label: string }) {
  // Text + color, never color alone (spec 12 §5, §16).
  return (
    <p role="status" className={`inline-block rounded-md border px-3 py-1.5 text-sm ${TONES[tone]}`}>
      {label}
    </p>
  );
}
