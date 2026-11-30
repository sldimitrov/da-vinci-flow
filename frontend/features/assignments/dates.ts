/** Today as "YYYY-MM-DD" in the browser's time zone (the backend rejects future dates). */
export function localToday(): string {
  const now = new Date();
  return new Date(now.getTime() - now.getTimezoneOffset() * 60_000).toISOString().slice(0, 10);
}
