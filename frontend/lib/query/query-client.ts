import { QueryClient } from "@tanstack/react-query";

export function makeQueryClient() {
  return new QueryClient({
    defaultOptions: {
      queries: {
        // Internal admin tool: data changes mostly through this UI, which
        // invalidates the affected queries after each mutation.
        staleTime: 30_000,
        retry: 1,
      },
    },
  });
}
