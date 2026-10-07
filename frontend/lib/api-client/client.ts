import createFetchClient from "openapi-fetch";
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

/** TanStack Query hooks: `api.useQuery("get", "/api/v1/...")`, `api.useMutation(...)`. */
export const api = createQueryClient(apiFetch);
