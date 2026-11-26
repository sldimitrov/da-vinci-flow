import { api } from "@/lib/api-client/client";

/**
 * The signed-in user (GET /api/v1/auth/me): name, company, roles, permissions.
 * `error.error.code === "UNAUTHENTICATED"` means nobody is signed in.
 * The same request also gives the browser its CSRF cookie.
 */
export function useMe() {
  return api.useQuery("get", "/api/v1/auth/me", {}, { retry: false, staleTime: 60_000 });
}

/** Query key of useMe(), for invalidating or clearing it after login/logout. */
export const ME_QUERY_KEY = ["get", "/api/v1/auth/me"] as const;
