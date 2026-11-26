"use client";

import Image from "next/image";
import Link from "next/link";
import { usePathname } from "next/navigation";

import { findNavItem, navigation, showBuildStatus } from "@/lib/navigation";

export function Sidebar() {
  const pathname = usePathname();
  const active = findNavItem(pathname);

  const activeNavigation = navigation.filter((category) => !category.hidden)

  return (
    <div className="flex w-14 shrink-0 flex-col border-r border-border bg-surface shell:w-64">
      <Link href="/" aria-label="Da Vinci Flow — начало"
        className="flex h-14 shrink-0 items-center justify-center border-b border-border px-2 shell:justify-start shell:px-4">
        {/* The emblem when the sidebar is narrow, the full logo when it is wide. */}
        <Image src="/brand/logo-mark.png" alt="" width={40} height={40} priority className="shell:hidden" />
        <Image src="/brand/logo.png" alt="Da Vinci Flow" width={160} height={51} priority className="hidden shell:block" />
      </Link>
      <nav
        aria-label="Основна навигация"
        className="min-h-0 flex-1 overflow-y-auto pl-1 py-3"
      >
        {activeNavigation.map((group, index) => (
          <div key={group.label} className={index > 0 ? "mt-3 border-t border-border pt-3 shell:border-t-0 shell:pt-0" : ""}>
            <h2 className="sr-only px-4 pb-1 text-xs font-semibold uppercase tracking-wide text-muted shell:not-sr-only shell:block">
              {group.label}
            </h2>
            <ul>
              {group.items.map((item) => {
                const isActive = active?.item.href === item.href;
                const Icon = item.icon;
                return (
                  <li key={item.href}>
                    <Link
                      href={item.href}
                      title={item.label}
                      aria-current={isActive ? "page" : undefined}
                      className={[
                        "mx-2 flex items-center gap-3 rounded-md px-2.5 py-1.5 text-sm",
                        isActive
                          ? "bg-primary-soft font-semibold text-primary shadow-[inset_3px_0_0_var(--color-accent)]"
                          : "text-text hover:bg-canvas",
                      ].join(" ")}
                    >
                      <Icon aria-hidden="true" className="size-4 shrink-0" />
                      <span className="sr-only shell:not-sr-only">{item.label}</span>
                      {showBuildStatus && <BuildStatusDot ready={item.ready} />}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </div>
        ))}
      </nav>
    </div>
  );
}

/** Proof-of-concept marker: green = the screen works with real data, red = not built yet. */
function BuildStatusDot({ ready }: { ready: boolean }) {
  return (
    <span
      title={ready ? "Готово — работи с данни" : "Предстои"}
      className={`ml-auto hidden size-2 shrink-0 rounded-full shell:inline-block ${ready ? "bg-success" : "bg-danger"}`}
    >
      <span className="sr-only">{ready ? "(готово)" : "(предстои)"}</span>
    </span>
  );
}
