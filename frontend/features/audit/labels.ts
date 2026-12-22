/** Plain-language names for audit action codes and record types; unknown codes are shown as they are. */

export const AUDIT_ACTION_LABELS: Record<string, string> = {
  USER_LOGGED_IN: "Вход",
  USER_LOGGED_OUT: "Изход",
  PERMISSION_DENIED: "Отказан достъп",
  COMPANY_UPDATED: "Фирмата е променена",
  USER_CREATED: "Създаден потребител",
  USER_UPDATED: "Потребителят е променен",
  USER_ROLES_UPDATED: "Променени роли",
  COURSE_CREATED: "Създаден курс",
  COURSE_UPDATED: "Курсът е променен",
  PARTICIPANT_CREATED: "Създаден курсист",
  PARTICIPANT_UPDATED: "Курсистът е променен",
  PAYER_CREATED: "Създаден платец",
  PAYER_UPDATED: "Платецът е променен",
  ENROLLMENT_CREATED: "Създадено записване",
  ENROLLMENT_UPDATED: "Записването е променено",
  ENROLLMENT_PRICE_SET: "Цена на записването",
  ENROLLMENT_PAYMENT_PLAN_SET: "План за плащане",
  ENROLLMENT_ACTIVATED: "Записването е активирано",
  ENROLLMENT_CLOSED: "Записването е приключено",
  ENROLLMENT_PAYMENT_CONFIRMED: "Потвърдено плащане от курсист",
  ENROLLMENT_PAYMENT_REVERSED: "Сторнирано плащане от курсист",
  TRAINER_CREATED: "Създаден обучител",
  TRAINER_UPDATED: "Обучителят е променен",
  ASSIGNMENT_CREATED: "Създадено възлагане",
  ASSIGNMENT_UPDATED: "Възлагането е променено",
  ASSIGNMENT_FEE_SHARE_UPDATED: "Дял от хонорара",
  ASSIGNMENT_ACTIVE: "Възлагането е активирано",
  ASSIGNMENT_COMPLETED: "Възлагането е приключено",
  ASSIGNMENT_ACCEPTED: "Работата е приета",
  ASSIGNMENT_CALCULATED: "Хонорарът е одобрен",
  ASSIGNMENT_CONTRACT_READY: "Договор за подпис",
  ASSIGNMENT_CONTRACTED: "Договорено",
  ASSIGNMENT_PAID: "Отбелязано като платено",
  ASSIGNMENT_REPORTED: "Отбелязано като отчетено",
  ASSIGNMENT_CANCELLED: "Възлагането е анулирано",
  DECLARATION_CREATED: "Създадена декларация",
  DECLARATION_UPDATED: "Декларацията е променена",
  DECLARATION_CONFIRMED: "Декларацията е потвърдена",
  ACCEPTANCE_CREATED: "Започнато приемане",
  ACCEPTANCE_FINALIZED: "Приемането е завършено",
  CALCULATION_CREATED: "Изчислен хонорар",
  CALCULATION_APPROVED: "Одобрено изчисление",
  CONTRACT_DRAFTED: "Подготвен договор",
  CONTRACT_DRAFT_UPDATED: "Чернова на договора е променена",
  CONTRACT_SIGNED: "Подписан договор",
  LEGAL_RULE_VERSION_CREATED: "Нова версия на правни правила",
  LEGAL_RULE_UPDATED: "Правните правила са променени",
  LEGAL_RULE_ACTIVATED: "Активирани правни правила",
  DOCUMENT_DOWNLOADED: "Изтеглен документ",
  EXPORT_DOWNLOADED: "Изтеглен експорт",
};

export const RESOURCE_TYPE_LABELS: Record<string, string> = {
  Company: "Фирма",
  User: "Потребител",
  Course: "Курс",
  Participant: "Курсист",
  Payer: "Платец",
  Enrollment: "Записване",
  Trainer: "Обучител",
  TrainerAssignment: "Възлагане",
  TrainerContract: "Договор",
  InsuranceDeclaration: "Декларация",
  Acceptance: "Приемане",
  FeeCalculation: "Изчисление",
  LegalRuleSet: "Правни правила",
};

export const DOCUMENT_TYPE_LABELS: Record<string, string> = {
  TRAINER_CONTRACT: "Договор (обр. 01)",
  INSURANCE_DECLARATION: "Декларация (обр. 02)",
  ACCEPTANCE_PROTOCOL: "Протокол (обр. 03)",
  TRAINERS: "Обучители (Excel)",
  PARTICIPANTS: "Курсисти (Excel)",
  COMPLIANCE_D1: "D1 (Excel)",
  COMPLIANCE_D6: "D6 (Excel)",
};

/** Records that have their own page; others are shown without a link. */
const RESOURCE_PATHS: Record<string, string> = {
  Course: "/courses",
  Participant: "/participants",
  Enrollment: "/enrollments",
  Trainer: "/trainers",
  TrainerAssignment: "/trainer-assignments",
  LegalRuleSet: "/legal-rules",
};

export function resourceHref(resourceType: string, resourceId: string): string | null {
  const base = RESOURCE_PATHS[resourceType];
  return base ? `${base}/${resourceId}` : null;
}

export function actionLabel(code: string): string {
  return AUDIT_ACTION_LABELS[code] ?? code;
}

/** "2026-11-12T08:05:00Z" → "12.11.2026 10:05" in the browser's time zone. */
export function formatDateTime(iso: string): string {
  const moment = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${pad(moment.getDate())}.${pad(moment.getMonth() + 1)}.${moment.getFullYear()} `
    + `${pad(moment.getHours())}:${pad(moment.getMinutes())}`;
}
