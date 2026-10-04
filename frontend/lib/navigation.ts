import {
  Archive,
  BookOpen,
  CalendarRange,
  ChartColumn,
  ClipboardList,
  FileCheck,
  FileOutput,
  FileText,
  FileUp,
  GitCompareArrows,
  GraduationCap,
  Handshake,
  Landmark,
  LayoutDashboard,
  ListTodo,
  Receipt,
  Scale,
  ScrollText,
  Settings,
  Undo2,
  Users,
  Wallet,
  type LucideIcon,
} from "lucide-react";

/**
 * Primary navigation, in the order of spec 12 §3.1.
 *
 * Hiding items a user may not access is a convenience only: the backend
 * enforces permissions (spec 12 §3.2). Permission filtering is added together
 * with authentication.
 */
export type NavItem = {
  label: string;
  href: string;
  icon: LucideIcon;
};

export type NavGroup = {
  label: string;
  hidden: boolean;
  items: NavItem[];
};

export const navigation: NavGroup[] = [
  {
    label: "Начало",
    hidden: false,
    items: [{ label: "Табло", href: "/", icon: LayoutDashboard }],
  },
  {
    label: "Курсове",
    hidden: false,
    items: [{ label: "Курсове", href: "/courses", icon: BookOpen }],
  },
  {
    label: "Курсисти и приходи",
    hidden: true,
    items: [
      { label: "Курсисти", href: "/participants", icon: Users },
      { label: "Записвания", href: "/enrollments", icon: ClipboardList },
      { label: "Банков импорт", href: "/bank-imports", icon: FileUp },
      { label: "Съпоставяне на плащания", href: "/bank-reconciliation", icon: GitCompareArrows },
      { label: "Документи за продажба", href: "/sales-documents", icon: Receipt },
      { label: "Възстановявания и анулации", href: "/refunds", icon: Undo2 },
    ],
  },
  {
    label: "Обучители и хонорари",
    hidden: false,
    items: [
      { label: "Обучители", href: "/trainers", icon: GraduationCap },
      { label: "Възлагания", href: "/trainer-assignments", icon: Handshake },
      { label: "Плащания", href: "/trainer-payouts", icon: Wallet },
      { label: "Отчетност", href: "/compliance", icon: FileCheck },
    ],
  },
  {
    label: "Фирмени отчети",
    hidden: true,
    items: [
      { label: "Табло на фирмата", href: "/company-reports", icon: ChartColumn },
      { label: "Отчетни периоди", href: "/company-reports/periods", icon: CalendarRange },
      { label: "Център за съпоставяне", href: "/company-reports/reconciliation", icon: Scale },
      { label: "Експорти", href: "/company-reports/exports", icon: FileOutput },
      { label: "Годишен пакет", href: "/company-reports/annual-pack", icon: Archive },
    ],
  },
  {
    label: "Система",
    hidden: false,
    items: [
      { label: "Документи", href: "/documents", icon: FileText },
      { label: "Фонови задачи", href: "/jobs", icon: ListTodo },
      { label: "Одит", href: "/audit", icon: ScrollText },
      { label: "Потребители и настройки", href: "/settings", icon: Settings },
      { label: "Правни правила", href: "/legal-rules", icon: Landmark },
    ],
  },
];

/**
 * The navigation item a pathname belongs to: the item whose href is the
 * longest prefix of the path, so "/company-reports/periods/2026" selects
 * "Отчетни периоди", not "Табло на фирмата".
 */
export function findNavItem(pathname: string): { group: NavGroup; item: NavItem } | null {
  let best: { group: NavGroup; item: NavItem } | null = null;
  for (const group of navigation) {
    for (const item of group.items) {
      const matches =
        item.href === "/"
          ? pathname === "/"
          : pathname === item.href || pathname.startsWith(`${item.href}/`);
      if (matches && (!best || item.href.length > best.item.href.length)) {
        best = { group, item };
      }
    }
  }
  return best;
}
