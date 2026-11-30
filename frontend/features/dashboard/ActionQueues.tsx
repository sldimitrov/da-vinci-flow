"use client";

import {
  AlertTriangle,
  BookOpen,
  Calculator,
  CheckCircle2,
  ClipboardCheck,
  ClipboardList,
  FilePen,
  Flag,
  Handshake,
  PlayCircle,
  type LucideIcon,
} from "lucide-react";
import Link from "next/link";

import { Loading } from "@/components/feedback/Loading";
import { api } from "@/lib/api-client/client";
import { formatDate, formatMoney } from "@/lib/formatting";

/**
 * Home dashboard (spec 12 §7.1): work that needs a person, each card a link
 * into the filtered list. All numbers come from the backend.
 */
export function ActionQueues() {
  const { data, error, isPending } = api.useQuery("get", "/api/v1/home/action-queues");

  if (isPending) return <Loading page label="Зареждане на таблото…" />;
  if (error || !data) return <p className="text-danger" role="alert">Таблото не можа да се зареди.</p>;

  const { enrollments, assignments, courses } = data;
  const todo = (enrollments ? enrollments.overdue_count + enrollments.draft_count : 0)
    + (assignments ? assignments.to_activate_count + assignments.to_complete_count + assignments.to_accept_count
      + assignments.to_calculate_count + assignments.contract_to_prepare_count + assignments.contract_to_sign_count : 0);

  return (
    <div className="space-y-6">
      <p className="text-sm text-muted">Към {formatDate(data.as_of)}</p>

      {todo === 0 && (
        <div className="flex items-center gap-3 rounded-lg border border-success/30 bg-success/5 px-4 py-3 text-success">
          <CheckCircle2 aria-hidden="true" className="size-5" />
          <span className="font-medium">Няма изискващи действие задачи.</span>
        </div>
      )}

      {enrollments && (
        <Section title="Курсисти и плащания">
          <Card href="/enrollments?overdue=true" icon={AlertTriangle} tone="danger" count={enrollments.overdue_count}
            title="Просрочени вноски"
            detail={enrollments.overdue_amounts.map((m) => formatMoney(m.amount, m.currency)).join(" · ") || "Няма просрочени"} />
          <Card href="/enrollments?status=DRAFT" icon={FilePen} tone="warning" count={enrollments.draft_count}
            title="Записвания за довършване" detail="Липсва цена, план или активиране" />
          <Card href="/enrollments?status=ACTIVE" icon={ClipboardList} count={enrollments.active_count}
            title="Активни записвания" detail="Текущи курсисти" />
        </Section>
      )}

      {assignments && (
        // In the ADR-0002 order: run the course, accept, calculate, then the contract.
        <Section title="Обучители">
          <Card href="/trainer-assignments?status=DRAFT" icon={PlayCircle} tone="warning"
            count={assignments.to_activate_count} title="За активиране" detail="Периодът на услугата е започнал" />
          <Card href="/trainer-assignments?status=ACTIVE" icon={Flag} tone="warning"
            count={assignments.to_complete_count} title="За приключване" detail="Периодът на услугата е изтекъл" />
          <Card href="/trainer-assignments?status=COMPLETED" icon={ClipboardCheck} tone="warning"
            count={assignments.to_accept_count} title="За приемане" detail="Протокол за приета работа" />
          <Card href="/trainer-assignments?status=ACCEPTED" icon={Calculator} tone="warning"
            count={assignments.to_calculate_count} title="За изчисляване" detail="Хонорар — счетоводител" />
          <Card href="/trainer-assignments?status=CALCULATED" icon={FilePen} tone="warning"
            count={assignments.contract_to_prepare_count} title="Договори за подготовка" detail="Хонорарът е одобрен" />
          <Card href="/trainer-assignments?status=CONTRACT_READY" icon={FilePen} tone="warning"
            count={assignments.contract_to_sign_count} title="Договори за подпис" detail="Подготвени, чакат подпис" />
          <Card href="/trainer-assignments?status=ACTIVE" icon={Handshake} count={assignments.active_count}
            title="Активни възлагания" detail="Обучители в момента" />
        </Section>
      )}

      {courses && (
        <Section title="Курсове">
          <Card href="/courses?status=OPEN" icon={BookOpen} count={courses.open_count}
            title="Отворени за записване" detail="Приемат курсисти" />
          <Card href="/courses?status=ACTIVE" icon={BookOpen} count={courses.active_count}
            title="Текущи курсове" detail="В момента се провеждат" />
        </Section>
      )}
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section>
      <h2 className="mb-2 text-base font-semibold text-primary">{title}</h2>
      <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">{children}</div>
    </section>
  );
}

const TONES = {
  danger: "text-danger",
  warning: "text-warning",
  neutral: "text-primary",
};

/** A number with a label; highlighted only when there is something to do. */
function Card({ href, icon: Icon, count, title, detail, tone = "neutral" }: {
  href: string; icon: LucideIcon; count: number; title: string; detail: string; tone?: keyof typeof TONES;
}) {
  const active = count > 0;
  return (
    <Link href={href}
      className="group flex animate-fade-in items-start gap-3 rounded-lg border border-border bg-surface p-4 transition hover:-translate-y-0.5 hover:border-primary/40 hover:shadow-sm">
      <Icon aria-hidden="true" className={`mt-0.5 size-5 shrink-0 ${active ? TONES[tone] : "text-muted"}`} />
      <div className="min-w-0">
        <div className={`text-2xl font-semibold tabular-nums ${active ? TONES[tone] : "text-muted"}`}>{count}</div>
        <div className="font-medium text-text group-hover:text-primary">{title}</div>
        <div className="truncate text-xs text-muted">{detail}</div>
      </div>
    </Link>
  );
}
