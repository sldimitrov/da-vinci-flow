import type { ReactNode } from "react";

type Props = {
  title: string;
  /** Module > Entity > Code/Name (spec 12 §3.2). The last entry is the current page. */
  breadcrumbs?: string[];
  /** Contextual actions, right-aligned. At most one primary action (spec 12 §4.1). */
  actions?: ReactNode;
};

/** Page header region of the shell (spec 12 §4). */
export function PageHeader({ title, breadcrumbs = [], actions }: Props) {
  return (
    <header className="mb-5 flex items-end justify-between gap-4 border-b border-border pb-3">
      <div>
        {breadcrumbs.length > 0 && (
          <nav aria-label="Навигационна пътека" className="mb-1 text-xs text-muted">
            <ol className="flex flex-wrap items-center gap-1">
              {breadcrumbs.map((crumb, index) => (
                <li key={`${index}-${crumb}`} className="flex items-center gap-1">
                  {index > 0 && <span aria-hidden="true">›</span>}
                  <span aria-current={index === breadcrumbs.length - 1 ? "page" : undefined}>
                    {crumb}
                  </span>
                </li>
              ))}
            </ol>
          </nav>
        )}
        <h1 className="text-xl font-semibold text-primary">{title}</h1>
      </div>
      {actions && <div className="flex shrink-0 items-center gap-2">{actions}</div>}
    </header>
  );
}
