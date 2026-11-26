import { UserMenu } from "./UserMenu";

/** The bar above the page; the logo and home link are at the top of the sidebar. */
export function TopBar() {
  const isStaging = process.env.NEXT_PUBLIC_APP_ENV === "staging";

  return (
    <header className="flex h-14 shrink-0 items-center gap-4 border-b border-border bg-primary px-4 text-white">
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
