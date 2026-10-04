import Link from "next/link";
import { UserRound } from "lucide-react";

/**
 * Top bar (spec 12 §4): company context, environment badge (staging only)
 * and the user menu. Company and user come from the session once
 * authentication exists; until then they show placeholders.
 */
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

      <div className="ml-auto flex items-center gap-4 text-sm">
        <span>
          <span className="text-white/70">Фирма: </span>
          <span>—</span>
        </span>
        <span className="flex items-center gap-1.5 text-white/70">
          <UserRound aria-hidden="true" className="size-4" />
          Не сте влезли
        </span>
      </div>
    </header>
  );
}
