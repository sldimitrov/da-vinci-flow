"use client";

import { useQueryClient } from "@tanstack/react-query";
import { LogOut, UserRound } from "lucide-react";
import { useRouter } from "next/navigation";

import { api } from "@/lib/api-client/client";
import { apiError } from "@/lib/api-client/errors";
import { useMe } from "@/lib/auth/use-me";

/** Company and user in the top bar, with logout (spec 12 §4). */
export function UserMenu() {
  const router = useRouter();
  const queryClient = useQueryClient();
  const { data: me } = useMe();
  function goToLogin() {
    // Forget everything fetched for this user before showing the login page.
    queryClient.clear();
    router.replace("/login");
  }

  const logout = api.useMutation("post", "/api/v1/auth/logout", {
    onSuccess: goToLogin,
    onError: (error) => {
      // Already signed out (e.g. the session expired): same result as success.
      if (apiError(error)?.code === "UNAUTHENTICATED") goToLogin();
      // Anything else: the session is still active, so stay and show the error
      // instead of pretending the user was signed out.
    },
  });
  const logoutFailed = logout.isError && apiError(logout.error)?.code !== "UNAUTHENTICATED";

  if (!me) return null;

  return (
    <div className="flex items-center gap-4 text-sm">
      <span>
        <span className="text-white/70">Фирма: </span>
        <span>{me.company.legal_name}</span>
      </span>
      <span className="flex items-center gap-1.5">
        <UserRound aria-hidden="true" className="size-4" />
        {me.full_name}
      </span>
      <button
        type="button"
        onClick={() => logout.mutate({})}
        disabled={logout.isPending}
        className="flex items-center gap-1.5 rounded px-2 py-1 text-white/90 hover:bg-white/10"
      >
        <LogOut aria-hidden="true" className="size-4" />
        Изход
      </button>
      {logoutFailed && (
        <span role="alert" className="rounded bg-danger px-2 py-0.5 text-xs font-semibold">
          Изходът не успя. Опитайте отново.
        </span>
      )}
    </div>
  );
}
