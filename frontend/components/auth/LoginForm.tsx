"use client";

import { useQueryClient } from "@tanstack/react-query";
import { useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, type FormEvent } from "react";

import { api } from "@/lib/api-client/client";
import { apiError } from "@/lib/api-client/errors";
import { safeNextPath } from "@/lib/auth/redirect";
import { ME_QUERY_KEY, useMe } from "@/lib/auth/use-me";

export function LoginForm() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const next = safeNextPath(useSearchParams().get("next"));
  // Also fetches the CSRF cookie the login request needs.
  const me = useMe();
  const login = api.useMutation("post", "/api/v1/auth/login");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");

  // Already signed in: go straight to the app.
  useEffect(() => {
    if (me.data) router.replace(next);
  }, [me.data, router, next]);

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    login.mutate(
      { body: { email, password } },
      {
        onSuccess: (user) => {
          queryClient.setQueryData([...ME_QUERY_KEY, {}], user);
          router.replace(next);
        },
      },
    );
  }

  // A 500 or a proxy failure has a plain-text body: treat it like a network error.
  const errorCode = login.error ? apiError(login.error)?.code ?? "NETWORK" : null;
  const errorMessage =
    errorCode === "INVALID_CREDENTIALS"
      ? "Невалиден имейл или парола."
      : errorCode === "VALIDATION_FAILED"
        ? "Въведете валиден имейл и парола."
        : errorCode
          ? "Входът не е успешен. Опитайте отново."
          : null;

  return (
    <form onSubmit={onSubmit} className="w-full max-w-sm space-y-4 rounded-lg border border-border bg-surface p-6 shadow-sm">
      <h1 className="text-xl font-semibold text-primary">Вход</h1>

      <div className="space-y-1">
        <label htmlFor="email" className="block text-sm font-medium">Имейл</label>
        <input
          id="email"
          type="email"
          autoComplete="username"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          className="w-full rounded-md border border-border px-3 py-2"
        />
      </div>

      <div className="space-y-1">
        <label htmlFor="password" className="block text-sm font-medium">Парола</label>
        <input
          id="password"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          className="w-full rounded-md border border-border px-3 py-2"
        />
      </div>

      {errorMessage && (
        <p role="alert" className="rounded-md border border-danger/30 bg-danger/5 px-3 py-2 text-sm text-danger">
          {errorMessage}
        </p>
      )}

      <button
        type="submit"
        disabled={login.isPending}
        className="w-full rounded-md bg-primary px-4 py-2 font-medium text-white hover:bg-primary-hover disabled:opacity-60"
      >
        {login.isPending ? "Влизане…" : "Вход"}
      </button>
    </form>
  );
}
