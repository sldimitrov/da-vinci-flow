/**
 * Display formatting (spec 12 §5). Display only: never use these values for
 * calculations; the backend owns all business arithmetic.
 */

/**
 * "2026-11-02" → "02.11.2026". A plain date is split directly, so no time zone can shift the day.
 * A timestamp ("2026-10-13T21:00:00Z") is a moment in UTC: it is shown as the local calendar day.
 * Prefer a date field from the API (e.g. signed_on) when the business day matters.
 */
export function formatDate(isoDate: string | null | undefined): string {
  if (!isoDate) return "—";
  if (isoDate.length > 10) {
    const moment = new Date(isoDate);
    const pad = (n: number) => String(n).padStart(2, "0");
    return `${pad(moment.getDate())}.${pad(moment.getMonth() + 1)}.${moment.getFullYear()}`;
  }
  const [year, month, day] = isoDate.split("-");
  return `${day}.${month}.${year}`;
}

const moneyFormat = new Intl.NumberFormat("bg-BG", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

/** "6.58" → "6,58%" (a percent the backend already worked out). */
export function formatPercent(percent: string | null | undefined): string {
  if (percent === null || percent === undefined || percent === "") return "";
  return `${percent.replace(".", ",")}%`;
}

/** "1450.00" + "EUR" → "1 450,00 EUR": fixed 2 decimals, explicit currency code. */
export function formatMoney(amount: string | null | undefined, currency: string): string {
  if (amount === null || amount === undefined || amount === "") return "—";
  return `${moneyFormat.format(Number(amount))} ${currency}`;
}
