import createFetchClient, { type Middleware } from "openapi-fetch";
import createQueryClient from "openapi-react-query";

import type { paths } from "./schema";

/**
 * Typed API client, generated from backend/openapi/schema.yaml (spec 06 §15).
 * Regenerate the types after an API change with `npm run api:generate`.
 *
 * Requests go to the same origin as the page (`/api/v1/...`). In development
 * Next.js forwards them to Django (next.config.ts), so session cookies work.
 */
export const apiFetch = createFetchClient<paths>({ baseUrl: "" });

const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);

function readCookie(name: string): string | undefined {
  if (typeof document === "undefined") return undefined;
  return document.cookie
    .split("; ")
    .find((part) => part.startsWith(`${name}=`))
    ?.split("=")[1];
}

/**
 * Django protects every change (POST/PATCH/DELETE) against cross-site request
 * forgery: the request must echo the `csrftoken` cookie in the X-CSRFToken
 * header. GET /api/v1/auth/me sets that cookie.
 */
const csrfMiddleware: Middleware = {
  onRequest({ request }) {
    if (!SAFE_METHODS.has(request.method)) {
      const token = readCookie("csrftoken");
      if (token) request.headers.set("X-CSRFToken", token);
    }
    return request;
  },
};

apiFetch.use(csrfMiddleware);

/** TanStack Query hooks: `api.useQuery("get", "/api/v1/...")`, `api.useMutation(...)`. */
export const api = createQueryClient(apiFetch);
