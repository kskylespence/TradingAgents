const marketDay = new Intl.DateTimeFormat("en-CA", {
  timeZone: "America/New_York",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
});

/**
 * Today on the US market, as YYYY-MM-DD.
 *
 * The server judges "today" the same way (`get_current_date` in
 * `tradingagents/dataflows/date_window.py`): a run dated before it is a past
 * run, and gets no live-only data.
 */
export function marketToday(now: Date = new Date()): string {
  const part = Object.fromEntries(
    marketDay.formatToParts(now).map(({ type, value }) => [type, value]),
  );
  return `${part.year}-${part.month}-${part.day}`;
}
