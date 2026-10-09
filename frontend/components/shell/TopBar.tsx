import Link from "next/link";

import { UserMenu } from "./UserMenu";

export function TopBar() {
  const isStaging = process.env.NEXT_PUBLIC_APP_ENV === "staging";

  return (
    <header className="flex h-12 shrink-0 items-center gap-4 border-b border-border bg-primary px-4 text-white">
      <Link href="/" className="font-semibold tracking-tight">
        Da Vinci Flow
      </Link>

      {isStaging && (
        <span className="rounded bg-warning px-2 py-0.5 text-xs font-semibold uppercase">
          Staging
        </span>
      )}

      <div className="ml-auto">
        <UserMenu />
      </div>
    </header>
  );
}
