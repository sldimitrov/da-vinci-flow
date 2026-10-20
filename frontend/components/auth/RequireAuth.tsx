"use client";

import { usePathname, useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";

import { Loading } from "@/components/feedback/Loading";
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
  const signedOut = !!error && "error" in error && error.error.code === "UNAUTHENTICATED";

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
