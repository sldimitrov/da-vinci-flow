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

export type NavItem = {
  label: string;
  href: string;
  icon: LucideIcon;
  /** Proof of concept: the screen works with real data (green dot) or is still a placeholder (red). */
  ready: boolean;
};

/** Show the green/red build-status dots in the sidebar (everywhere except production). */
export const showBuildStatus = process.env.NEXT_PUBLIC_APP_ENV !== "production";

export type NavGroup = {
  label: string;
  hidden: boolean;
  items: NavItem[];
};

export const navigation: NavGroup[] = [
  {
    label: "Начало",
    hidden: false,
    items: [{ label: "Табло", href: "/", icon: LayoutDashboard, ready: true }],
  },
  {
    label: "Курсове",
    hidden: false,
    items: [{ label: "Курсове", href: "/courses", icon: BookOpen, ready: true }],
  },
  {
    label: "Курсисти и приходи",
    hidden: false,
    items: [
      { label: "Курсисти", href: "/participants", icon: Users, ready: true },
      { label: "Записвания", href: "/enrollments", icon: ClipboardList, ready: true },
      // { label: "Банков импорт", href: "/bank-imports", icon: FileUp, ready: false },
      // { label: "Съпоставяне на плащания", href: "/bank-reconciliation", icon: GitCompareArrows, ready: false },
      // { label: "Документи за продажба", href: "/sales-documents", icon: Receipt, ready: false },
      // { label: "Възстановявания и анулации", href: "/refunds", icon: Undo2, ready: false },
    ],
  },
  {
    label: "Обучители и хонорари",
    hidden: false,
    items: [
      { label: "Обучители", href: "/trainers", icon: GraduationCap, ready: true },
      { label: "Възлагания", href: "/trainer-assignments", icon: Handshake, ready: true },
      { label: "Плащания", href: "/trainer-payouts", icon: Wallet, ready: false },
      { label: "Отчетност", href: "/compliance", icon: FileCheck, ready: true },
    ],
  },
  {
    label: "Фирмени отчети",
    hidden: true,
    items: [
      { label: "Табло на фирмата", href: "/company-reports", icon: ChartColumn, ready: false },
      { label: "Отчетни периоди", href: "/company-reports/periods", icon: CalendarRange, ready: false },
      { label: "Център за съпоставяне", href: "/company-reports/reconciliation", icon: Scale, ready: false },
      { label: "Експорти", href: "/company-reports/exports", icon: FileOutput, ready: false },
      { label: "Годишен пакет", href: "/company-reports/annual-pack", icon: Archive, ready: false },
    ],
  },
  {
    label: "Система",
    hidden: false,
    items: [
      { label: "Документи", href: "/documents", icon: FileText, ready: true },
      // { label: "Фонови задачи", href: "/jobs", icon: ListTodo, ready: false },
      { label: "Одит", href: "/audit", icon: ScrollText, ready: true },
      { label: "Потребители и настройки", href: "/settings", icon: Settings, ready: true },
      { label: "Правни правила", href: "/legal-rules", icon: Landmark, ready: true },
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
