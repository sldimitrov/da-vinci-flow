"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import {findNavItem, navigation} from "@/lib/navigation";

export function Sidebar() {
  const pathname = usePathname();
  const active = findNavItem(pathname);

  const activeNavigation = navigation.filter((category) => !category.hidden)

  return (
    <nav
      aria-label="Основна навигация"
      className="w-14 pl-1 shrink-0 overflow-y-auto border-r border-border bg-surface py-3 shell:w-64"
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
                        ? "bg-primary-soft font-semibold text-primary"
                        : "text-text hover:bg-canvas",
                    ].join(" ")}
                  >
                    <Icon aria-hidden="true" className="size-4 shrink-0" />
                    <span className="sr-only shell:not-sr-only">{item.label}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      ))}
    </nav>
  );
}
