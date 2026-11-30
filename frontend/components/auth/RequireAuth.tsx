"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { Loading } from "@/components/feedback/Loading";
import { apiError } from "@/lib/api-client/errors";
import { useMe } from "@/lib/auth/use-me";

/**
 * Shows its children only to signed-in users; everyone else is sent to
 * /login. Convenience only: the backend refuses every API call without a
 * session anyway (spec 12 §3.2).
 */
export function RequireAuth({ children }: { children: ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const { data, error, isPending } = useMe();
  // apiError: a 500 or a proxy failure gives a plain-text body, not the error envelope.
  const signedOut = apiError(error)?.code === "UNAUTHENTICATED";

  useEffect(() => {
    if (signedOut) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [signedOut, router, pathname]);

  if (data) return <>{children}</>;
  if (isPending || signedOut) {
    return <Loading page />;
  }
  return (
    <p className="p-6 text-danger" role="alert">
      Няма връзка със сървъра. Опитайте отново по-късно.
    </p>
  );
}
